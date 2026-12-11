import asyncio
import json

from fastapi import APIRouter, Depends, Request, status
from sqlalchemy import select
from sqlalchemy.orm import Session
from sse_starlette.sse import EventSourceResponse

from app.db import get_db
from app.errors import DomainError
from app.models import (
    Project,
    StyleAsset,
    StyleAssetComponent,
    StyleAssetVersion,
    StyleEvaluation,
    StyleJob,
    StyleJobStep,
    StyleSource,
    utcnow,
)
from app.routers.projects import get_project
from app.schemas.style import (
    AssetDetail,
    AssetOut,
    AssetPatch,
    AssetVersionOut,
    BlendCreate,
    ChooseIn,
    EvaluationCreate,
    EvaluationOut,
    JobDetail,
    JobOut,
    JobStepOut,
    SourceCreate,
    SourceDetail,
    SourceOut,
    StyleGuideImport,
    StyleGuidePayload,
)
from app.style.assets import (
    create_blend,
    current_version,
    delete_asset,
    get_asset_or_404,
    import_asset,
    list_assets,
    update_asset,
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


@router.get("/projects/{project_id}/style/assets", response_model=list[AssetOut])
def list_project_assets(
    project: Project = Depends(get_project), db: Session = Depends(get_db)
) -> list[StyleAsset]:
    return list_assets(db, project.id)


@router.get("/style/assets/{asset_id}", response_model=AssetDetail)
def get_asset_detail(asset_id: str, db: Session = Depends(get_db)) -> AssetDetail:
    asset = get_asset_or_404(db, asset_id)
    version = current_version(db, asset)
    components = list(
        db.scalars(
            select(StyleAssetComponent).where(StyleAssetComponent.asset_id == asset.id)
        ).all()
    )
    return AssetDetail(
        **AssetOut.model_validate(asset).model_dump(),
        version=AssetVersionOut.model_validate(version),
        components=[
            {"asset_id": item.component_asset_id, "weight": item.weight} for item in components
        ],
    )


@router.patch("/style/assets/{asset_id}", response_model=AssetDetail)
def patch_asset(asset_id: str, payload: AssetPatch, db: Session = Depends(get_db)) -> AssetDetail:
    asset = get_asset_or_404(db, asset_id)
    update_asset(db, asset, payload)
    return get_asset_detail(asset_id, db)


@router.delete("/style/assets/{asset_id}", status_code=204)
def remove_asset(asset_id: str, db: Session = Depends(get_db)) -> None:
    delete_asset(db, get_asset_or_404(db, asset_id))


@router.post("/projects/{project_id}/style/assets/blend", response_model=AssetOut, status_code=201)
def blend_assets(
    payload: BlendCreate,
    project: Project = Depends(get_project),
    db: Session = Depends(get_db),
) -> StyleAsset:
    return create_blend(db, project.id, payload)


@router.get("/style/assets/{asset_id}/style-guide", response_model=StyleGuidePayload)
def export_style_guide(asset_id: str, db: Session = Depends(get_db)) -> StyleGuidePayload:
    asset = get_asset_or_404(db, asset_id)
    version = current_version(db, asset)
    return StyleGuidePayload.model_validate(version.style_guide_json)


@router.post("/projects/{project_id}/style/assets/import", response_model=AssetOut, status_code=201)
def import_style_guide(
    payload: StyleGuideImport,
    project: Project = Depends(get_project),
    db: Session = Depends(get_db),
) -> StyleAsset:
    return import_asset(db, project.id, payload)


@router.get("/style/assets/{asset_id}/versions", response_model=list[AssetVersionOut])
def list_versions(asset_id: str, db: Session = Depends(get_db)) -> list[StyleAssetVersion]:
    get_asset_or_404(db, asset_id)
    return list(
        db.scalars(
            select(StyleAssetVersion)
            .where(StyleAssetVersion.asset_id == asset_id)
            .order_by(StyleAssetVersion.version.desc())
        ).all()
    )


@router.get("/style/assets/{asset_id}/versions/{version}", response_model=AssetVersionOut)
def get_version(asset_id: str, version: int, db: Session = Depends(get_db)) -> StyleAssetVersion:
    get_asset_or_404(db, asset_id)
    item = db.scalar(
        select(StyleAssetVersion).where(
            StyleAssetVersion.asset_id == asset_id, StyleAssetVersion.version == version
        )
    )
    if item is None:
        raise DomainError("asset_version_not_found", "版本不存在", 404)
    return item


def _evaluation_out(evaluation: StyleEvaluation) -> EvaluationOut:
    revealed = evaluation.preference is not None
    return EvaluationOut(
        id=evaluation.id,
        asset_id=evaluation.asset_id,
        prompt=evaluation.prompt,
        variant_a_text=evaluation.variant_a_text,
        variant_b_text=evaluation.variant_b_text,
        metrics_json=evaluation.metrics_json,
        preference=evaluation.preference,
        revealed=revealed,
        mapping=evaluation.mapping_json if revealed else None,
        created_at=evaluation.created_at,
    )


@router.post(
    "/style/assets/{asset_id}/evaluations",
    response_model=EvaluationOut,
    status_code=202,
)
async def create_evaluation(
    asset_id: str,
    payload: EvaluationCreate,
    request: Request,
    db: Session = Depends(get_db),
) -> EvaluationOut:
    asset = get_asset_or_404(db, asset_id)
    version = current_version(db, asset)
    active = db.scalar(
        select(StyleJob.id).where(
            StyleJob.project_id == asset.project_id,
            StyleJob.status.in_(("queued", "running")),
        )
    )
    if active:
        raise DomainError("style_job_in_progress", "项目已有文风任务", 409, {"job_id": active})
    evaluation = StyleEvaluation(
        project_id=asset.project_id,
        asset_id=asset.id,
        asset_version_id=version.id,
        prompt=payload.prompt,
        mapping_json={},
        metrics_json={},
    )
    db.add(evaluation)
    db.flush()
    job = StyleJob(
        project_id=asset.project_id,
        kind="evaluate",
        subject_id=asset.id,
        config_json={
            "prompt": payload.prompt,
            "target_words": payload.target_words,
            "asset_version_id": version.id,
            "evaluation_id": evaluation.id,
        },
    )
    db.add(job)
    db.flush()
    evaluation.job_id = job.id
    db.commit()
    db.refresh(evaluation)
    start_style_task(request.app, job.id)
    return _evaluation_out(evaluation)


@router.get("/style/assets/{asset_id}/evaluations", response_model=list[EvaluationOut])
def list_evaluations(asset_id: str, db: Session = Depends(get_db)) -> list[EvaluationOut]:
    get_asset_or_404(db, asset_id)
    items = db.scalars(
        select(StyleEvaluation)
        .where(StyleEvaluation.asset_id == asset_id)
        .order_by(StyleEvaluation.created_at.desc(), StyleEvaluation.id.desc())
    ).all()
    return [_evaluation_out(item) for item in items]


@router.get("/style/evaluations/{evaluation_id}", response_model=EvaluationOut)
def get_evaluation(evaluation_id: str, db: Session = Depends(get_db)) -> EvaluationOut:
    evaluation = db.get(StyleEvaluation, evaluation_id)
    if evaluation is None:
        raise DomainError("evaluation_not_found", "评测不存在", 404)
    return _evaluation_out(evaluation)


@router.post("/style/evaluations/{evaluation_id}/choose", response_model=EvaluationOut)
def choose_evaluation(
    evaluation_id: str, payload: ChooseIn, db: Session = Depends(get_db)
) -> EvaluationOut:
    evaluation = db.get(StyleEvaluation, evaluation_id)
    if evaluation is None:
        raise DomainError("evaluation_not_found", "评测不存在", 404)
    if not evaluation.variant_a_text:
        raise DomainError("evaluation_not_ready", "评测尚未完成", 409)
    if evaluation.preference is not None:
        raise DomainError("evaluation_already_chosen", "已经提交过偏好", 409)
    evaluation.preference = payload.preference
    evaluation.revealed_at = utcnow()
    db.commit()
    db.refresh(evaluation)
    return _evaluation_out(evaluation)

