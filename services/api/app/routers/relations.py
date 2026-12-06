from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.db import get_db
from app.errors import DomainError
from app.models import Project, Relation
from app.routers.projects import get_project
from app.schemas.relation import RelationCreate, RelationOut, RelationUpdate
from app.services.validation import validate_relation_endpoints

router = APIRouter(prefix="/api/projects/{project_id}/relations", tags=["relations"])


@router.post("", response_model=RelationOut, status_code=status.HTTP_201_CREATED)
def create_relation(
    payload: RelationCreate,
    project: Project = Depends(get_project),
    db: Session = Depends(get_db),
) -> Relation:
    validate_relation_endpoints(db, project.id, payload.source_id, payload.target_id, payload.type)
    relation = Relation(project_id=project.id, **payload.model_dump())
    db.add(relation)
    db.commit()
    db.refresh(relation)
    return relation


@router.patch("/{relation_id}", response_model=RelationOut)
def update_relation(
    relation_id: str,
    payload: RelationUpdate,
    project: Project = Depends(get_project),
    db: Session = Depends(get_db),
) -> Relation:
    relation = db.get(Relation, relation_id)
    if relation is None or relation.project_id != project.id:
        raise DomainError("relation_not_found", "关系不存在", 404)
    data = payload.model_dump(exclude_unset=True)
    version = data.pop("version")
    if relation.version != version:
        raise DomainError(
            "version_conflict",
            "关系已被修改，请刷新后重试",
            409,
            {"current_version": relation.version},
        )
    validate_relation_endpoints(
        db,
        project.id,
        data.get("source_id", relation.source_id),
        data.get("target_id", relation.target_id),
        data.get("type", relation.type),
    )
    for key, value in data.items():
        setattr(relation, key, value)
    relation.version += 1
    db.commit()
    db.refresh(relation)
    return relation


@router.delete("/{relation_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_relation(
    relation_id: str,
    project: Project = Depends(get_project),
    db: Session = Depends(get_db),
) -> None:
    relation = db.get(Relation, relation_id)
    if relation is None or relation.project_id != project.id:
        raise DomainError("relation_not_found", "关系不存在", 404)
    db.delete(relation)
    db.commit()
