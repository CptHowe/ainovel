import asyncio
import json

from fastapi import APIRouter, Depends, Request, status
from sqlalchemy import select
from sqlalchemy.orm import Session
from sse_starlette.sse import EventSourceResponse

from app.db import get_db
from app.errors import DomainError
from app.models import Project, StyleJob, StyleJobStep, StyleSource
from app.routers.projects import get_project
from app.schemas.style import (
    JobDetail,
    JobOut,
    JobStepOut,
    SourceCreate,
    SourceDetail,
    SourceOut,
)
from app.style.runner import start_style_task
from app.style.sources import create_source, delete_source, read_source_text

router = APIRouter(prefix="/api", tags=["style"])
TERMINAL = {"succeeded", "failed", "cancelled", "interrupted"}


@router.post(
    "/projects/{project_id}/style/sources",
    response_model=SourceOut,
    status_code=status.HTTP_201_CREATED,
)
def import_source(
    payload: SourceCreate,
    project: Project = Depends(get_project),
    db: Session = Depends(get_db),
) -> StyleSource:
    return create_source(db, project.id, payload)


@router.get("/projects/{project_id}/style/sources", response_model=list[SourceOut])
def list_sources(
    project: Project = Depends(get_project), db: Session = Depends(get_db)
) -> list[StyleSource]:
    return list(
        db.scalars(
            select(StyleSource)
            .where(StyleSource.project_id == project.id)
            .order_by(StyleSource.created_at.desc())
        ).all()
    )


@router.get("/style/sources/{source_id}", response_model=SourceDetail)
def get_source(source_id: str, db: Session = Depends(get_db)) -> SourceDetail:
    source = db.get(StyleSource, source_id)
    if source is None:
        raise DomainError("source_not_found", "语料不存在", 404)
    text = read_source_text(source)
    return SourceDetail(
        **SourceOut.model_validate(source).model_dump(),
        preview=text[:200],
    )


@router.delete("/style/sources/{source_id}", status_code=status.HTTP_204_NO_CONTENT)
def remove_source(source_id: str, db: Session = Depends(get_db)) -> None:
    source = db.get(StyleSource, source_id)
    if source is None:
        raise DomainError("source_not_found", "语料不存在", 404)
    delete_source(db, source)


def _job_detail(db: Session, job: StyleJob) -> JobDetail:
    steps = db.scalars(
        select(StyleJobStep).where(StyleJobStep.job_id == job.id).order_by(StyleJobStep.seq)
    ).all()
    return JobDetail(
        **JobOut.model_validate(job).model_dump(),
        steps=[
            JobStepOut(
                seq=step.seq,
                stage=step.stage,
                status=step.status,
                summary=step.output_summary,
                error=step.error,
            )
            for step in steps
        ],
    )


@router.post("/style/sources/{source_id}/analyze", response_model=JobOut, status_code=202)
async def analyze_source(source_id: str, request: Request, db: Session = Depends(get_db)) -> StyleJob:
    source = db.get(StyleSource, source_id)
    if source is None:
        raise DomainError("source_not_found", "语料不存在", 404)
    active = db.scalar(
        select(StyleJob.id).where(
            StyleJob.project_id == source.project_id,
            StyleJob.status.in_(("queued", "running")),
        )
    )
    if active:
        raise DomainError("style_job_in_progress", "项目已有文风任务", 409, {"job_id": active})
    job = StyleJob(
        project_id=source.project_id,
        kind="analyze",
        subject_id=source.id,
        config_json={"max_chunks": 12, "snippet_count": 3},
    )
    db.add(job)
    db.commit()
    db.refresh(job)
    start_style_task(request.app, job.id)
    return job


@router.get("/style/jobs/{job_id}", response_model=JobDetail)
def get_job(job_id: str, db: Session = Depends(get_db)) -> JobDetail:
    job = db.get(StyleJob, job_id)
    if job is None:
        raise DomainError("style_job_not_found", "任务不存在", 404)
    return _job_detail(db, job)


@router.post("/style/jobs/{job_id}/cancel", response_model=JobOut)
def cancel_job(job_id: str, db: Session = Depends(get_db)) -> StyleJob:
    job = db.get(StyleJob, job_id)
    if job is None:
        raise DomainError("style_job_not_found", "任务不存在", 404)
    if job.status in TERMINAL:
        raise DomainError("job_not_active", "任务已结束", 409)
    job.cancel_requested = True
    db.commit()
    db.refresh(job)
    return job


@router.get("/style/jobs/{job_id}/events")
async def stream_job(job_id: str, request: Request) -> EventSourceResponse:
    async def event_stream():
        seen: dict[int, str] = {}
        snapshot_sent = False
        last_status = None
        last_progress = -1
        while True:
            with request.app.state.session_factory() as db:
                job = db.get(StyleJob, job_id)
                if job is None:
                    yield {"event": "error", "data": json.dumps({"message": "任务不存在"}, ensure_ascii=False)}
                    return
                steps = db.scalars(
                    select(StyleJobStep).where(StyleJobStep.job_id == job_id).order_by(StyleJobStep.seq)
                ).all()
                if not snapshot_sent:
                    yield {
                        "event": "snapshot",
                        "data": json.dumps(
                            {
                                "job": JobOut.model_validate(job).model_dump(mode="json"),
                                "steps": [
                                    {"seq": step.seq, "stage": step.stage, "status": step.status, "summary": step.output_summary}
                                    for step in steps
                                ],
                            },
                            ensure_ascii=False,
                        ),
                    }
                    snapshot_sent = True
                if job.status != last_status or job.progress != last_progress:
                    last_status, last_progress = job.status, job.progress
                    yield {
                        "event": "job_status",
                        "data": json.dumps(
                            {"job_id": job.id, "status": job.status, "stage": job.stage, "progress": job.progress},
                            ensure_ascii=False,
                        ),
                    }
                for step in steps:
                    if seen.get(step.seq) == step.status:
                        continue
                    seen[step.seq] = step.status
                    event = "stage_completed" if step.status == "succeeded" else "stage_started"
                    yield {
                        "event": event,
                        "data": json.dumps(
                            {"seq": step.seq, "stage": step.stage, "summary": step.output_summary, "error": step.error},
                            ensure_ascii=False,
                        ),
                    }
                if job.status in TERMINAL:
                    yield {"event": "done", "data": json.dumps({"job_id": job.id, "status": job.status}, ensure_ascii=False)}
                    return
            await asyncio.sleep(0.5)

    return EventSourceResponse(event_stream(), sep="\n", ping=15)

