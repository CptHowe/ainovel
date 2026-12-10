import asyncio

from sqlalchemy import func, select, update
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session, sessionmaker

from app.models import (
    StyleAsset,
    StyleAssetVersion,
    StyleJob,
    StyleJobStep,
    StyleSource,
    utcnow,
)
from app.style.analyzer import analyze_text
from app.style.renderer import render_style_guide
from app.style.sources import read_source_text
from app.writing.llm import WritingLLM, WritingLLMError


def mark_interrupted_style_jobs(session_factory: sessionmaker[Session]) -> None:
    try:
        with session_factory() as db:
            db.execute(
                update(StyleJob)
                .where(StyleJob.status.in_(("queued", "running")))
                .values(status="interrupted", finished_at=utcnow())
            )
            db.commit()
    except OperationalError:
        return


def next_version(db: Session, asset_id: str) -> int:
    current = db.scalar(
        select(func.max(StyleAssetVersion.version)).where(
            StyleAssetVersion.asset_id == asset_id
        )
    )
    return int(current or 0) + 1


def _start_step(db: Session, job: StyleJob, stage: str, summary: str) -> StyleJobStep:
    seq = db.scalar(select(func.max(StyleJobStep.seq)).where(StyleJobStep.job_id == job.id)) or 0
    step = StyleJobStep(
        job_id=job.id,
        seq=seq + 1,
        stage=stage,
        status="running",
        input_summary=summary,
        started_at=utcnow(),
    )
    db.add(step)
    job.stage = stage
    db.commit()
    db.refresh(step)
    return step


def _finish_step(db: Session, step: StyleJobStep, summary: str, output: dict | None = None) -> None:
    step.status = "succeeded"
    step.output_summary = summary
    step.output_json = output
    step.finished_at = utcnow()
    db.commit()


def _fail(db: Session, job: StyleJob, exc: Exception) -> None:
    step = db.scalar(
        select(StyleJobStep)
        .where(StyleJobStep.job_id == job.id, StyleJobStep.status == "running")
        .order_by(StyleJobStep.seq.desc())
    )
    if step:
        step.status = "failed"
        step.error = str(exc)
        step.finished_at = utcnow()
    job.status = "failed"
    job.error_code = exc.code if isinstance(exc, WritingLLMError) else "style_job_failed"
    job.error_message = getattr(exc, "message", str(exc))[:1000]
    job.finished_at = utcnow()
    if job.kind == "analyze":
        source = db.get(StyleSource, job.subject_id)
        if source:
            source.status = "failed"
            source.error = job.error_message
    db.commit()


class StyleJobCancelled(Exception):
    pass


def _check_cancel(db: Session, job: StyleJob) -> None:
    db.refresh(job)
    if job.cancel_requested:
        raise StyleJobCancelled()


class StyleJobRunner:
    def __init__(self, llm: WritingLLM, session_factory: sessionmaker[Session]) -> None:
        self.llm = llm
        self.session_factory = session_factory

    async def execute(self, job_id: str) -> None:
        with self.session_factory() as db:
            job = db.get(StyleJob, job_id)
            if job is None:
                return
            job.status = "running"
            job.started_at = utcnow()
            db.commit()
            try:
                if job.kind == "analyze":
                    await self._analyze(db, job)
                else:
                    await self._evaluate(db, job)
            except StyleJobCancelled:
                db.rollback()
                cancelled = db.get(StyleJob, job_id)
                if cancelled:
                    cancelled.status = "cancelled"
                    cancelled.finished_at = utcnow()
                    db.commit()
            except Exception as exc:
                db.rollback()
                failed = db.get(StyleJob, job_id)
                if failed:
                    _fail(db, failed, exc)

    async def _analyze(self, db: Session, job: StyleJob) -> None:
        source = db.get(StyleSource, job.subject_id)
        if source is None:
            raise WritingLLMError("source_not_found", "语料不存在")
        source.status = "analyzing"
        db.commit()
        _check_cancel(db, job)
        text = read_source_text(source)
        step = _start_step(db, job, "analyze", f"{len(text)} 字符")
        result = await analyze_text(text, self.llm, source_id=source.id)
        _check_cancel(db, job)
        _finish_step(
            db,
            step,
            f"{result.confidence} / {len(result.snippets)} 片段",
            {"confidence": result.confidence},
        )

        asset = db.scalar(
            select(StyleAsset).where(
                StyleAsset.source_id == source.id, StyleAsset.kind == "source"
            )
        )
        if asset is None:
            asset = StyleAsset(
                project_id=source.project_id,
                source_id=source.id,
                name=source.title,
                kind="source",
                status="active",
            )
            db.add(asset)
            db.flush()
        version_number = next_version(db, asset.id)
        guide = render_style_guide(
            asset.id,
            version_number,
            asset.name,
            result.stats,
            result.profile,
            result.snippets,
        )
        version = StyleAssetVersion(
            asset_id=asset.id,
            version=version_number,
            stats_json=result.stats.model_dump(),
            profile_json=result.profile.model_dump(),
            style_guide_json=guide.model_dump(mode="json"),
            snippets_json=[item.model_dump() for item in result.snippets],
            confidence=result.confidence,
            note="自动分析",
        )
        db.add(version)
        db.flush()
        asset.current_version_id = version.id
        source.status = "ready"
        job.result_json = {"asset_id": asset.id, "version": version_number}
        job.config_json = {**job.config_json, "asset_id": asset.id}
        job.status = "succeeded"
        job.progress = 100
        job.finished_at = utcnow()
        db.commit()

    async def _evaluate(self, db: Session, job: StyleJob) -> None:
        from app.style.evaluator import generate_variants

        asset = db.get(StyleAsset, job.subject_id)
        if asset is None or not asset.current_version_id:
            raise WritingLLMError("asset_not_found", "风格资产不存在")
        version = db.get(StyleAssetVersion, asset.current_version_id)
        if version is None:
            raise WritingLLMError("asset_version_not_found", "风格版本不存在")
        step = _start_step(db, job, "evaluate", "生成双版本")
        _check_cancel(db, job)
        result = await generate_variants(
            self.llm,
            prompt=job.config_json["prompt"],
            guide=version.style_guide_json,
            target_stats=version.stats_json,
            target_words=int(job.config_json.get("target_words", 800)),
        )
        _check_cancel(db, job)
        _finish_step(db, step, "双版本与指标完成", {"mapping": result.mapping})
        from app.models import StyleEvaluation

        evaluation = db.get(StyleEvaluation, job.config_json["evaluation_id"])
        if evaluation is None:
            raise WritingLLMError("evaluation_not_found", "评测不存在")
        evaluation.variant_a_text = result.a_text
        evaluation.variant_b_text = result.b_text
        evaluation.mapping_json = result.mapping
        evaluation.metrics_json = result.metrics
        job.status = "succeeded"
        job.progress = 100
        job.result_json = {"evaluation_id": evaluation.id}
        job.finished_at = utcnow()
        db.commit()


def start_style_task(app, job_id: str) -> None:
    task = asyncio.create_task(StyleJobRunner(app.state.style_llm, app.state.session_factory).execute(job_id))
    app.state.style_tasks.add(task)
    task.add_done_callback(app.state.style_tasks.discard)
