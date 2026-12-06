from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.db import get_db
from app.errors import DomainError
from app.models import Entity, Project
from app.routers.projects import get_project
from app.schemas.entity import EntityCreate, EntityOut, EntityUpdate
from app.services.validation import (
    ensure_unique_entity,
    entity_references,
    normalize_attributes,
)

router = APIRouter(prefix="/api/projects/{project_id}/entities", tags=["entities"])


@router.post("", response_model=EntityOut, status_code=status.HTTP_201_CREATED)
def create_entity(
    payload: EntityCreate,
    project: Project = Depends(get_project),
    db: Session = Depends(get_db),
) -> Entity:
    ensure_unique_entity(db, project.id, payload.type, payload.name)
    data = payload.model_dump()
    data["attributes_json"] = normalize_attributes(payload.type, payload.attributes_json)
    entity = Entity(project_id=project.id, **data)
    db.add(entity)
    db.commit()
    db.refresh(entity)
    return entity


@router.patch("/{entity_id}", response_model=EntityOut)
def update_entity(
    entity_id: str,
    payload: EntityUpdate,
    project: Project = Depends(get_project),
    db: Session = Depends(get_db),
) -> Entity:
    entity = db.get(Entity, entity_id)
    if entity is None or entity.project_id != project.id:
        raise DomainError("entity_not_found", "实体不存在", 404)
    data = payload.model_dump(exclude_unset=True)
    version = data.pop("version")
    if entity.version != version:
        raise DomainError(
            "version_conflict",
            "实体已被修改，请刷新后重试",
            409,
            {"current_version": entity.version},
        )
    entity_type = data.get("type", entity.type)
    if "type" in data or "name" in data:
        ensure_unique_entity(
            db,
            project.id,
            entity_type,
            data.get("name", entity.name),
            exclude_id=entity.id,
        )
    if "attributes_json" in data:
        data["attributes_json"] = normalize_attributes(entity_type, data["attributes_json"])
    for key, value in data.items():
        setattr(entity, key, value)
    entity.version += 1
    db.commit()
    db.refresh(entity)
    return entity


@router.delete("/{entity_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_entity(
    entity_id: str,
    project: Project = Depends(get_project),
    db: Session = Depends(get_db),
) -> None:
    entity = db.get(Entity, entity_id)
    if entity is None or entity.project_id != project.id:
        raise DomainError("entity_not_found", "实体不存在", 404)
    references = entity_references(db, entity.id)
    if any(references.values()):
        raise DomainError(
            "entity_referenced",
            "实体仍被关系或事件引用，请先解除引用",
            409,
            {"references": references},
        )
    db.delete(entity)
    db.commit()
