from __future__ import annotations

import json
from typing import TypeVar

from pydantic import BaseModel, ValidationError
from sqlalchemy import func, select
from sqlalchemy.orm import Session, sessionmaker

from app.models import (
    Chapter,
    ChapterVersion,
    GenerationRun,
    GenerationStep,
    OutlineNode,
    PatchItem,
    Project,
    ProposedPatch,
    Scene,
    utcnow,
)
from app.services.chapter_service import next_version_number, replace_scenes
from app.writing.context import build_context
from app.writing.lint import count_words, lint_chapter
from app.writing.llm import WritingLLM, WritingLLMError
from app.writing.prompts import (
    CONTINUITY_SYSTEM,
    CRITIC_SYSTEM,
    CURATOR_SYSTEM,
    PLANNER_SYSTEM,
    REVISER_SYSTEM,
    WRITER_SYSTEM,
)
from app.writing.schemas import (
    ChapterPlan,
    ContinuityReport,
    CuratorOutput,
    LintReport,
    ReviewReport,
    StyleGuide,
)

T = TypeVar("T", bound=BaseModel)


class RunCancelled(Exception):
    pass


def run_steps(db: Session, run_id: str) -> list[GenerationStep]:
    return list(
        db.scalars(select(GenerationStep).where(GenerationStep.run_id == run_id)).all()
    )


class WritingOrchestrator:
    def __init__(self, llm: WritingLLM, session_factory: sessionmaker[Session]) -> None:
        self.llm = llm
        self.session_factory = session_factory

    async def execute(self, run_id: str) -> None:
        with self.session_factory() as db:
            run = db.get(GenerationRun, run_id)
            if run is None:
                return
            if run.cancel_requested:
                self._cancel(db, run)
                return
            run.status = "running"
            run.started_at = utcnow()
            db.commit()
            try:
                await self._pipeline(db, run)
            except RunCancelled:
                db.rollback()
                cancelled = db.get(GenerationRun, run_id)
                if cancelled is not None:
                    self._cancel(db, cancelled)
            except Exception as exc:
                db.rollback()
                failed = db.get(GenerationRun, run_id)
                if failed is not None:
                    self._fail(db, failed, exc)

    async def _pipeline(self, db: Session, run: GenerationRun) -> None:
        chapter = db.get(Chapter, run.chapter_id)
        if chapter is None:
            raise WritingLLMError("chapter_not_found", "章节不存在")
        project = db.get(Project, chapter.project_id)
        if project is None:
            raise WritingLLMError("project_not_found", "项目不存在")
        outline = db.get(OutlineNode, chapter.outline_node_id)
        scenes = db.scalars(
            select(Scene).where(Scene.chapter_id == chapter.id).order_by(Scene.order_index)
        ).all()
        config = run.config_json or {}
        target_words = int(config.get("target_words", chapter.target_words or 3000))
        budget = int(config.get("context_budget", 12000))
        guide_data = chapter.style_guide_json or config.get("style_guide") or {}
        guide = StyleGuide.model_validate(guide_data)

        step = self._start_step(db, run, "context", "system", "组装分层上下文")
        pack = build_context(
            db, project, chapter, list(scenes), run.instructions, budget, guide=guide
        )
        self._finish_step(
            db,
            step,
            f"{len(pack.text)} 字符，截断 {len(pack.truncated)} 段",
            {"sections": pack.sections, "truncated": pack.truncated},
        )
        self._progress(db, run, "context", 5)

        plan = await self._plan(db, run, pack, outline)
        text = await self._draft(db, run, pack, plan)
        report, continuity, lint = await self._audit(db, run, pack, text, target_words, guide)
        max_rounds = int(config.get("max_revision_rounds", 2))
        for index in range(max_rounds):
            if self._passed(report, continuity, lint):
                break
            text = await self._revise(db, run, pack, text, report, continuity, lint, index + 1)
            report, continuity, lint = await self._audit(
                db, run, pack, text, target_words, guide
            )
        await self._persist(db, run, chapter, plan, text, report, continuity, lint, target_words)

    async def _plan(
        self, db: Session, run: GenerationRun, pack, outline: OutlineNode | None
    ) -> ChapterPlan:
        self._check_cancel(db, run)
        step = self._start_step(db, run, "plan", "planner", "根据大纲生成细纲")
        self._progress(db, run, "plan", 20)
        user = (
            f"大纲节点：{outline.title if outline else ''}\n"
            f"{outline.summary if outline else ''}\n请生成细纲。"
        )
        plan = await self._json_model(db, run, ChapterPlan, PLANNER_SYSTEM, user, pack.text)
        chapter = db.get(Chapter, run.chapter_id)
        if chapter is None:
            raise WritingLLMError("chapter_not_found", "章节不存在")
        replace_scenes(db, chapter, _plan_to_input(plan))
        self._finish_step(db, step, f"生成 {len(plan.scenes)} 个场景", plan.model_dump())
        return plan

    async def _draft(
        self, db: Session, run: GenerationRun, pack, plan: ChapterPlan
    ) -> str:
        self._check_cancel(db, run)
        step = self._start_step(db, run, "draft", "writer", "按细纲写正文")
        self._progress(db, run, "draft", 45)
        user = f"细纲：\n{plan.model_dump_json(indent=2)}\n请写出完整章节正文。"
        text = await self.llm.generate_text(
            system=WRITER_SYSTEM,
            messages=[{"role": "user", "content": user}],
            context=pack.text,
        )
        self._finish_step(db, step, f"草稿 {count_words(text)} 字", {"text": text})
        return text

    async def _audit(
        self,
        db: Session,
        run: GenerationRun,
        pack,
        text: str,
        target_words: int,
        guide: StyleGuide,
    ) -> tuple[ReviewReport, ContinuityReport, LintReport]:
        self._check_cancel(db, run)
        step = self._start_step(db, run, "audit", "critic", "审稿与体检")
        lint = lint_chapter(text, target_words, guide)
        critic = await self._json_model(
            db, run, ReviewReport, CRITIC_SYSTEM, f"正文：\n{text}", pack.text
        )
        continuity = await self._json_model(
            db, run, ContinuityReport, CONTINUITY_SYSTEM, f"正文：\n{text}", pack.text
        )
        summary = f"评分 {critic.score:.1f}，问题 {len(critic.issues)}，lint fail={lint.has_fail}"
        self._finish_step(
            db,
            step,
            summary,
            {
                "critic": critic.model_dump(),
                "continuity": continuity.model_dump(),
                "lint": lint.model_dump(),
            },
        )
        audits = len([item for item in run_steps(db, run.id) if item.stage == "audit"])
        self._progress(db, run, "audit", min(85, 60 + 10 * audits))
        return critic, continuity, lint

    async def _revise(
        self,
        db: Session,
        run: GenerationRun,
        pack,
        text: str,
        report: ReviewReport,
        continuity: ContinuityReport,
        lint: LintReport,
        round_number: int,
    ) -> str:
        self._check_cancel(db, run)
        step = self._start_step(db, run, "revise", "reviser", f"第 {round_number} 轮修订")
        issues = [
            {
                "severity": item.severity,
                "category": item.category,
                "quote": item.quote,
                "suggestion": item.suggestion,
            }
            for item in report.issues
        ] + [
            {
                "severity": item.severity,
                "category": "continuity",
                "quote": item.quote,
                "suggestion": item.suggestion,
            }
            for item in continuity.issues
        ] + [
            {"severity": "major", "category": "style", "quote": "", "suggestion": issue.message}
            for issue in lint.issues
            if issue.level == "fail"
        ]
        user = (
            f"原稿：\n{text}\n\n问题清单：\n"
            f"{json.dumps(issues[:12], ensure_ascii=False)}\n请输出修订后的完整正文。"
        )
        revised = await self.llm.generate_text(
            system=REVISER_SYSTEM,
            messages=[{"role": "user", "content": user}],
            context=pack.text,
        )
        self._finish_step(db, step, f"修订 {count_words(revised)} 字", {"text": revised})
        return revised

    async def _persist(
        self,
        db: Session,
        run: GenerationRun,
        chapter: Chapter,
        plan: ChapterPlan,
        text: str,
        report: ReviewReport,
        continuity: ContinuityReport,
        lint: LintReport,
        target_words: int,
    ) -> None:
        self._check_cancel(db, run)
        self._progress(db, run, "curate", 90)
        step = self._start_step(db, run, "curate", "curator", "提取圣经补丁")
        curator = await self._json_model(
            db,
            run,
            CuratorOutput,
            CURATOR_SYSTEM,
            f"正文：\n{text}\n细纲：{plan.model_dump_json()}",
            "无",
        )
        version = ChapterVersion(
            chapter_id=chapter.id,
            version=next_version_number(db, chapter.id),
            content=text,
            word_count=count_words(text),
            plan_json=plan.model_dump(),
            review_json={
                "critic": report.model_dump(),
                "continuity": continuity.model_dump(),
            },
            metrics_json={"lint": lint.model_dump(), "target_words": target_words},
            status="draft",
            run_id=run.id,
        )
        db.add(version)
        db.flush()
        if curator.items:
            patch = ProposedPatch(
                project_id=chapter.project_id,
                session_id=None,
                message_id=None,
                source="writing",
                run_id=run.id,
                summary=(curator.summary or plan.summary or "写作补丁")[:500],
            )
            db.add(patch)
            db.flush()
            for item in curator.items:
                db.add(
                    PatchItem(
                        patch_id=patch.id,
                        op=item.op,
                        kind=item.kind,
                        target_id=item.target_id,
                        base_version=item.base_version,
                        payload_json=item.payload,
                    )
                )
        chapter.summary = plan.summary
        chapter.status = "drafted"
        self._finish_step(db, step, curator.summary or "无圣经变更", curator.model_dump())
        run.status = "succeeded"
        run.stage = "persist"
        run.progress = 100
        run.finished_at = utcnow()
        db.commit()

    def _passed(
        self, report: ReviewReport, continuity: ContinuityReport, lint: LintReport
    ) -> bool:
        blocking = [
            issue for issue in report.issues if issue.severity in ("blocker", "major")
        ]
        blocking += [issue for issue in continuity.issues if issue.severity == "blocker"]
        return report.score >= 3.8 and not blocking and not lint.has_fail

    async def _json_model(
        self, db: Session, run: GenerationRun, model: type[T], system: str, user: str, context: str
    ) -> T:
        messages = [{"role": "user", "content": user}]
        last_error = ""
        for _ in range(3):
            self._check_cancel(db, run)
            raw = await self.llm.generate_json(
                system=system, messages=messages, context=context
            )
            try:
                return model.model_validate_json(raw)
            except ValidationError as exc:
                last_error = str(exc)
                messages.extend(
                    [
                        {"role": "assistant", "content": raw},
                        {
                            "role": "user",
                            "content": f"输出不符合 schema：{last_error}。请只输出修正后的 JSON。",
                        },
                    ]
                )
        raise WritingLLMError("invalid_llm_output", last_error or "结构化输出失败")

    def _check_cancel(self, db: Session, run: GenerationRun) -> None:
        db.refresh(run)
        if run.cancel_requested:
            raise RunCancelled()

    def _start_step(
        self, db: Session, run: GenerationRun, stage: str, agent: str, input_summary: str
    ) -> GenerationStep:
        seq = (
            db.scalar(
                select(func.max(GenerationStep.seq)).where(
                    GenerationStep.run_id == run.id
                )
            )
            or 0
        )
        step = GenerationStep(
            run_id=run.id,
            seq=seq + 1,
            stage=stage,
            agent=agent,
            status="running",
            input_summary=input_summary,
            started_at=utcnow(),
        )
        db.add(step)
        run.stage = stage
        db.commit()
        db.refresh(step)
        return step

    def _finish_step(
        self, db: Session, step: GenerationStep, summary: str, output: dict
    ) -> None:
        step.status = "succeeded"
        step.output_summary = summary
        step.output_json = output
        step.finished_at = utcnow()
        db.commit()

    def _progress(
        self, db: Session, run: GenerationRun, stage: str, progress: int
    ) -> None:
        run.stage = stage
        run.progress = progress
        db.commit()

    def _cancel(self, db: Session, run: GenerationRun) -> None:
        step = db.scalar(
            select(GenerationStep)
            .where(GenerationStep.run_id == run.id, GenerationStep.status == "running")
            .order_by(GenerationStep.seq.desc())
        )
        if step:
            step.status = "skipped"
            step.finished_at = utcnow()
        run.status = "cancelled"
        run.finished_at = utcnow()
        db.commit()

    def _fail(self, db: Session, run: GenerationRun, exc: Exception) -> None:
        step = db.scalar(
            select(GenerationStep)
            .where(GenerationStep.run_id == run.id, GenerationStep.status == "running")
            .order_by(GenerationStep.seq.desc())
        )
        if step:
            step.status = "failed"
            step.error = str(exc)
            step.finished_at = utcnow()
        run.status = "failed"
        run.error_code = exc.code if isinstance(exc, WritingLLMError) else "writing_failed"
        run.error_message = getattr(exc, "message", str(exc))[:1000]
        run.finished_at = utcnow()
        db.commit()


def _plan_to_input(plan: ChapterPlan):
    from app.schemas.chapter import PlanIn, SceneInput

    return PlanIn(
        scenes=[
            SceneInput(
                title=scene.title,
                goal=scene.goal,
                conflict=scene.conflict,
                turn=scene.turn,
                pov_name=scene.pov,
                location_name=scene.location,
                beats=scene.beats,
                estimated_words=scene.estimated_words,
            )
            for scene in plan.scenes
        ]
    )
