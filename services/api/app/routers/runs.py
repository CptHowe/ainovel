import asyncio
import json

from fastapi import APIRouter, Depends, Request, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session
from sse_starlette.sse import EventSourceResponse

from app.db import get_db
from app.errors import DomainError
from app.models import (
    ChapterVersion,
    GenerationRun,
    GenerationStep,
    PatchItem,
    ProposedPatch,
)
from app.schemas.patch import PatchOut
from app.schemas.writing_run import RunCreate, RunDetail, RunOut, StepOut
from app.services.chapter_service import get_chapter_or_404
from app.writing.prompts import PROMPT_VERSION
from app.writing.runner import start_writing_task

router = APIRouter(prefix="/api", tags=["writing-runs"])
TERMINAL = {"succeeded", "failed", "cancelled", "interrupted"}


def _run_detail(db: Session, run: GenerationRun) -> RunDetail:
    steps = db.scalars(
        select(GenerationStep)
        .where(GenerationStep.run_id == run.id)
        .order_by(GenerationStep.seq)
    ).all()
    patch = db.scalar(select(ProposedPatch).where(ProposedPatch.run_id == run.id))
    return RunDetail(
        **RunOut.model_validate(run).model_dump(),
        steps=[
            StepOut(
                seq=step.seq,
                stage=step.stage,
                agent=step.agent,
                status=step.status,
                summary=step.output_summary,
                error=step.error,
                started_at=step.started_at,
                finished_at=step.finished_at,
            )
            for step in steps
        ],
        patch=PatchOut.model_validate(patch) if patch else None,
    )


@router.post(
    "/chapters/{chapter_id}/runs",
    response_model=RunOut,
    status_code=status.HTTP_202_ACCEPTED,
)
async def create_run(
    chapter_id: str,
    payload: RunCreate,
    request: Request,
    db: Session = Depends(get_db),
) -> GenerationRun:
    chapter = get_chapter_or_404(db, chapter_id)
    active = db.scalar(
        select(GenerationRun.id).where(
            GenerationRun.project_id == chapter.project_id,
            GenerationRun.status.in_(("queued", "running")),
        )
    )
    if active:
        raise DomainError("run_in_progress", "项目已有生成任务", 409, {"run_id": active})
    settings = request.app.state.settings
    config = {
        "target_words": payload.target_words or chapter.target_words or 3000,
        "max_revision_rounds": payload.max_revision_rounds,
        "context_budget": payload.context_budget,
        "model": settings.llm_model,
        "prompt_version": PROMPT_VERSION,
        "temperature": settings.llm_temperature,
        "style_guide": chapter.style_guide_json or {},
    }
    run = GenerationRun(
        project_id=chapter.project_id,
        chapter_id=chapter.id,
        status="queued",
        instructions=payload.instructions,
        config_json=config,
    )
    db.add(run)
    db.commit()
    db.refresh(run)
    start_writing_task(request.app, run.id)
    return run


@router.get("/runs/{run_id}", response_model=RunDetail)
def get_run(run_id: str, db: Session = Depends(get_db)) -> RunDetail:
    run = db.get(GenerationRun, run_id)
    if run is None:
        raise DomainError("run_not_found", "生成任务不存在", 404)
    return _run_detail(db, run)


@router.post("/runs/{run_id}/cancel", response_model=RunOut)
def cancel_run(run_id: str, db: Session = Depends(get_db)) -> GenerationRun:
    run = db.get(GenerationRun, run_id)
    if run is None:
        raise DomainError("run_not_found", "生成任务不存在", 404)
    if run.status in TERMINAL:
        raise DomainError("run_not_active", "任务已结束", 409)
    run.cancel_requested = True
    db.commit()
    db.refresh(run)
    return run


@router.post(
    "/runs/{run_id}/retry",
    response_model=RunOut,
    status_code=status.HTTP_202_ACCEPTED,
)
async def retry_run(run_id: str, request: Request, db: Session = Depends(get_db)) -> GenerationRun:
    previous = db.get(GenerationRun, run_id)
    if previous is None:
        raise DomainError("run_not_found", "生成任务不存在", 404)
    if previous.status not in TERMINAL:
        raise DomainError("run_not_active", "任务尚未结束", 409)
    active = db.scalar(
        select(GenerationRun.id).where(
            GenerationRun.project_id == previous.project_id,
            GenerationRun.status.in_(("queued", "running")),
        )
    )
    if active:
        raise DomainError("run_in_progress", "项目已有生成任务", 409, {"run_id": active})
    run = GenerationRun(
        project_id=previous.project_id,
        chapter_id=previous.chapter_id,
        status="queued",
        instructions=previous.instructions,
        config_json=previous.config_json,
        retry_of=previous.id,
    )
    db.add(run)
    db.commit()
    db.refresh(run)
    start_writing_task(request.app, run.id)
    return run


def _terminal_events(db: Session, run: GenerationRun) -> list[tuple[str, dict]]:
    if run.status != "succeeded":
        return []
    events: list[tuple[str, dict]] = []
    version = db.scalar(
        select(ChapterVersion)
        .where(ChapterVersion.run_id == run.id)
        .order_by(ChapterVersion.version.desc())
    )
    if version is not None:
        events.append(
            (
                "artifact_ready",
                {
                    "run_id": run.id,
                    "version_id": version.id,
                    "version": version.version,
                    "word_count": version.word_count,
                },
            )
        )
    patch = db.scalar(
        select(ProposedPatch)
        .where(ProposedPatch.run_id == run.id)
        .order_by(ProposedPatch.created_at.desc(), ProposedPatch.id.desc())
    )
    if patch is not None:
        item_count = db.scalar(
            select(func.count(PatchItem.id)).where(PatchItem.patch_id == patch.id)
        )
        events.append(
            (
                "patch_created",
                {
                    "run_id": run.id,
                    "patch_id": patch.id,
                    "summary": patch.summary,
                    "item_count": int(item_count or 0),
                },
            )
        )
    return events


@router.get("/runs/{run_id}/events")
async def stream_run(run_id: str, request: Request, after: int = 0) -> EventSourceResponse:
    async def event_stream():
        seen: dict[int, str] = {}
        snapshot_sent = False
        terminal_sent = False
        last_status: str | None = None
        last_progress = -1
        while True:
            with request.app.state.session_factory() as db:
                run = db.get(GenerationRun, run_id)
                if run is None:
                    yield {
                        "event": "error",
                        "data": json.dumps({"message": "任务不存在"}, ensure_ascii=False),
                    }
                    return
                steps = db.scalars(
                    select(GenerationStep)
                    .where(GenerationStep.run_id == run_id)
                    .order_by(GenerationStep.seq)
                ).all()
                if not snapshot_sent:
                    yield {
                        "event": "snapshot",
                        "data": json.dumps(
                            {
                                "run": RunOut.model_validate(run).model_dump(mode="json"),
                                "steps": [
                                    {
                                        "seq": step.seq,
                                        "stage": step.stage,
                                        "agent": step.agent,
                                        "status": step.status,
                                        "summary": step.output_summary,
                                    }
                                    for step in steps
                                ],
                            },
                            ensure_ascii=False,
                        ),
                    }
                    snapshot_sent = True
                if run.status != last_status or run.progress != last_progress:
                    last_status = run.status
                    last_progress = run.progress
                    yield {
                        "event": "run_status",
                        "data": json.dumps(
                            {
                                "run_id": run.id,
                                "status": run.status,
                                "stage": run.stage,
                                "progress": run.progress,
                            },
                            ensure_ascii=False,
                        ),
                    }
                for step in steps:
                    if step.seq <= after or seen.get(step.seq) == step.status:
                        continue
                    seen[step.seq] = step.status
                    if step.status == "succeeded":
                        event = "stage_completed"
                    elif step.status == "failed":
                        event = "stage_failed"
                    else:
                        event = "stage_started"
                    yield {
                        "event": event,
                        "data": json.dumps(
                            {
                                "seq": step.seq,
                                "stage": step.stage,
                                "agent": step.agent,
                                "summary": step.output_summary,
                                "error": step.error,
                            },
                            ensure_ascii=False,
                        ),
                    }
                if run.status in TERMINAL:
                    if not terminal_sent:
                        terminal_sent = True
                        for event, data in _terminal_events(db, run):
                            yield {
                                "event": event,
                                "data": json.dumps(data, ensure_ascii=False),
                            }
                    yield {
                        "event": "done",
                        "data": json.dumps(
                            {"run_id": run.id, "status": run.status}, ensure_ascii=False
                        ),
                    }
                    return
            await asyncio.sleep(0.5)

    return EventSourceResponse(event_stream(), sep="\n", ping=15)
