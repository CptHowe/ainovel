from fastapi import APIRouter, Depends, status
from sqlalchemy import desc, select
from sqlalchemy.orm import Session

from app.db import get_db
from app.errors import DomainError
from app.models import Chapter, ChapterVersion, GenerationRun, Project, ProposedPatch, Scene
from app.routers.projects import get_project
from app.schemas.chapter import (
    ApproveIn,
    ApproveOut,
    ChapterCreate,
    ChapterDetail,
    ChapterOut,
    ChapterUpdate,
    PlanIn,
    SceneOut,
    VersionDetail,
    VersionSummary,
    VersionUpdate,
)
from app.schemas.patch import PatchOut
from app.services.chapter_service import (
    create_chapter,
    delete_chapter,
    get_chapter_or_404,
    list_chapters,
    replace_scenes,
)
from app.writing.lint import count_words

router = APIRouter(prefix="/api", tags=["chapters"])


@router.get("/projects/{project_id}/chapters", response_model=list[ChapterOut])
def list_project_chapters(
    project: Project = Depends(get_project), db: Session = Depends(get_db)
) -> list[Chapter]:
    return list_chapters(db, project.id)


@router.post(
    "/projects/{project_id}/chapters",
    response_model=ChapterOut,
    status_code=status.HTTP_201_CREATED,
)
def create_project_chapter(
    payload: ChapterCreate,
    project: Project = Depends(get_project),
    db: Session = Depends(get_db),
) -> Chapter:
    return create_chapter(db, project.id, payload.outline_node_id, payload.target_words)


@router.get("/chapters/{chapter_id}", response_model=ChapterDetail)
def get_chapter_detail(chapter_id: str, db: Session = Depends(get_db)) -> ChapterDetail:
    chapter = get_chapter_or_404(db, chapter_id)
    scenes = db.scalars(
        select(Scene).where(Scene.chapter_id == chapter.id).order_by(Scene.order_index)
    ).all()
    versions = db.scalars(
        select(ChapterVersion)
        .where(ChapterVersion.chapter_id == chapter.id)
        .order_by(desc(ChapterVersion.version))
    ).all()
    active = db.scalar(
        select(GenerationRun.id).where(
            GenerationRun.chapter_id == chapter.id,
            GenerationRun.status.in_(("queued", "running")),
        )
    )
    latest_patch = db.scalars(
        select(ProposedPatch)
        .join(GenerationRun, GenerationRun.id == ProposedPatch.run_id)
        .where(GenerationRun.chapter_id == chapter.id)
        .order_by(desc(ProposedPatch.created_at))
    ).first()
    return ChapterDetail(
        chapter=ChapterOut.model_validate(chapter),
        scenes=[SceneOut.model_validate(scene) for scene in scenes],
        versions=[VersionSummary.model_validate(version) for version in versions],
        active_run_id=active,
        latest_patch=PatchOut.model_validate(latest_patch) if latest_patch else None,
    )


@router.patch("/chapters/{chapter_id}", response_model=ChapterOut)
def update_chapter(
    chapter_id: str, payload: ChapterUpdate, db: Session = Depends(get_db)
) -> Chapter:
    chapter = get_chapter_or_404(db, chapter_id)
    data = payload.model_dump(exclude_unset=True)
    if "summary" in data and chapter.status != "approved":
        raise DomainError("chapter_not_approved", "只有定稿章节才能修改摘要", 409)
    if "style_guide" in data:
        chapter.style_guide_json = payload.style_guide.model_dump() if payload.style_guide else {}
        data.pop("style_guide")
    for key, value in data.items():
        setattr(chapter, key, value)
    db.commit()
    db.refresh(chapter)
    return chapter


@router.put("/chapters/{chapter_id}/plan", response_model=list[SceneOut])
def save_chapter_plan(
    chapter_id: str, payload: PlanIn, db: Session = Depends(get_db)
) -> list[Scene]:
    chapter = get_chapter_or_404(db, chapter_id)
    active = db.scalar(
        select(GenerationRun.id).where(
            GenerationRun.chapter_id == chapter.id,
            GenerationRun.status.in_(("queued", "running")),
        )
    )
    if active:
        raise DomainError("run_in_progress", "章节正在生成，不能修改细纲", 409, {"run_id": active})
    return replace_scenes(db, chapter, payload)


@router.get("/chapters/{chapter_id}/versions", response_model=list[VersionSummary])
def list_chapter_versions(chapter_id: str, db: Session = Depends(get_db)) -> list[ChapterVersion]:
    get_chapter_or_404(db, chapter_id)
    return list(
        db.scalars(
            select(ChapterVersion)
            .where(ChapterVersion.chapter_id == chapter_id)
            .order_by(desc(ChapterVersion.version))
        ).all()
    )


@router.get("/versions/{version_id}", response_model=VersionDetail)
def get_version(version_id: str, db: Session = Depends(get_db)) -> ChapterVersion:
    version = db.get(ChapterVersion, version_id)
    if version is None:
        raise DomainError("version_not_found", "版本不存在", 404)
    return version


@router.patch("/versions/{version_id}", response_model=VersionDetail)
def update_version(
    version_id: str, payload: VersionUpdate, db: Session = Depends(get_db)
) -> ChapterVersion:
    version = db.get(ChapterVersion, version_id)
    if version is None:
        raise DomainError("version_not_found", "版本不存在", 404)
    if version.status != "draft":
        raise DomainError("version_not_draft", "只有草稿版本可以编辑", 409)
    version.content = payload.content
    version.word_count = count_words(payload.content)
    db.commit()
    db.refresh(version)
    return version


@router.post("/versions/{version_id}/approve", response_model=ApproveOut)
def approve_version(
    version_id: str, payload: ApproveIn, db: Session = Depends(get_db)
) -> ApproveOut:
    version = db.get(ChapterVersion, version_id)
    if version is None:
        raise DomainError("version_not_found", "版本不存在", 404)
    if version.status != "draft":
        raise DomainError("version_not_draft", "只有草稿版本可以定稿", 409)
    chapter = get_chapter_or_404(db, version.chapter_id)
    critic = version.review_json.get("critic", {})
    blockers = [
        issue for issue in critic.get("issues", []) if issue.get("severity") == "blocker"
    ]
    warnings = [issue.get("suggestion", "存在阻断问题") for issue in blockers]
    if blockers and not payload.acknowledge_warnings:
        raise DomainError(
            "quality_warnings_unacknowledged",
            "存在阻断问题，请确认后再定稿",
            409,
            {"warnings": warnings},
        )
    approved = db.scalars(
        select(ChapterVersion).where(
            ChapterVersion.chapter_id == chapter.id,
            ChapterVersion.status == "approved",
        )
    ).all()
    for previous in approved:
        previous.status = "superseded"
    version.status = "approved"
    chapter.status = "approved"
    chapter.approved_version_id = version.id
    db.commit()
    db.refresh(version)
    return ApproveOut(
        version=VersionDetail.model_validate(version),
        chapter_status=chapter.status,
        warnings=warnings,
    )


@router.delete("/chapters/{chapter_id}", status_code=status.HTTP_204_NO_CONTENT)
def remove_chapter(chapter_id: str, db: Session = Depends(get_db)) -> None:
    delete_chapter(db, get_chapter_or_404(db, chapter_id))
