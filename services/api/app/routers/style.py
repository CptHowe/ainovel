from fastapi import APIRouter, Depends, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db import get_db
from app.errors import DomainError
from app.models import Project, StyleSource
from app.routers.projects import get_project
from app.schemas.style import SourceCreate, SourceDetail, SourceOut
from app.style.sources import create_source, delete_source, read_source_text

router = APIRouter(prefix="/api", tags=["style"])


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
