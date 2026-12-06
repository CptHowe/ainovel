from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.db import get_db
from app.models import (
    ChatMessage,
    ChatSession,
    Entity,
    Event,
    EventEntity,
    GraphLayout,
    OutlineNode,
    PatchItem,
    Project,
    ProposedPatch,
    Relation,
)
from app.schemas.bible import BibleOut
from app.schemas.project import ProjectCreate, ProjectOut, ProjectUpdate
from app.services.bible import get_bible

router = APIRouter(prefix="/api/projects", tags=["projects"])


def get_project(project_id: str, db: Session = Depends(get_db)) -> Project:
    project = db.get(Project, project_id)
    if project is None:
        raise HTTPException(
            status_code=404,
            detail={"code": "project_not_found", "message": "项目不存在"},
        )
    return project


@router.get("", response_model=list[ProjectOut])
def list_projects(db: Session = Depends(get_db)) -> list[Project]:
    return list(db.scalars(select(Project).order_by(Project.created_at.desc())).all())


@router.post("", response_model=ProjectOut, status_code=status.HTTP_201_CREATED)
def create_project(payload: ProjectCreate, db: Session = Depends(get_db)) -> Project:
    project = Project(**payload.model_dump())
    db.add(project)
    db.commit()
    db.refresh(project)
    return project


@router.get("/{project_id}", response_model=ProjectOut)
def get_project_detail(project: Project = Depends(get_project)) -> Project:
    return project


@router.patch("/{project_id}", response_model=ProjectOut)
def update_project(
    payload: ProjectUpdate,
    project: Project = Depends(get_project),
    db: Session = Depends(get_db),
) -> Project:
    for key, value in payload.model_dump(exclude_unset=True).items():
        setattr(project, key, value)
    db.commit()
    db.refresh(project)
    return project


@router.get("/{project_id}/bible", response_model=BibleOut)
def get_project_bible(
    project: Project = Depends(get_project),
    db: Session = Depends(get_db),
) -> BibleOut:
    return get_bible(db, project)


@router.delete("/{project_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_project(project: Project = Depends(get_project), db: Session = Depends(get_db)) -> None:
    project_id = project.id
    event_ids = select(Event.id).where(Event.project_id == project_id)
    session_ids = select(ChatSession.id).where(ChatSession.project_id == project_id)
    patch_ids = select(ProposedPatch.id).where(ProposedPatch.project_id == project_id)
    db.execute(delete(PatchItem).where(PatchItem.patch_id.in_(patch_ids)))
    db.execute(delete(ProposedPatch).where(ProposedPatch.project_id == project_id))
    db.execute(delete(ChatMessage).where(ChatMessage.session_id.in_(session_ids)))
    db.execute(delete(ChatSession).where(ChatSession.project_id == project_id))
    db.execute(delete(GraphLayout).where(GraphLayout.project_id == project_id))
    db.execute(delete(EventEntity).where(EventEntity.event_id.in_(event_ids)))
    db.execute(delete(Event).where(Event.project_id == project_id))
    db.execute(delete(Relation).where(Relation.project_id == project_id))
    db.execute(delete(OutlineNode).where(OutlineNode.project_id == project_id))
    db.execute(delete(Entity).where(Entity.project_id == project_id))
    db.delete(project)
    db.commit()
