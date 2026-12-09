from fastapi import APIRouter, Depends, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.db import get_db
from app.errors import DomainError
from app.models import Chapter, OutlineNode, Project
from app.routers.projects import get_project
from app.schemas.outline import OutlineNodeCreate, OutlineNodeOut, OutlineNodeUpdate
from app.services.validation import validate_outline_parent

router = APIRouter(prefix="/api/projects/{project_id}/outline", tags=["outline"])


def _next_order_index(db: Session, project_id: str, parent_id: str | None) -> float:
    current = db.scalar(
        select(func.max(OutlineNode.order_index)).where(
            OutlineNode.project_id == project_id,
            OutlineNode.parent_id == parent_id,
        )
    )
    return float(current or 0.0) + 1.0


@router.post("", response_model=OutlineNodeOut, status_code=status.HTTP_201_CREATED)
def create_outline_node(
    payload: OutlineNodeCreate,
    project: Project = Depends(get_project),
    db: Session = Depends(get_db),
) -> OutlineNode:
    validate_outline_parent(db, project.id, None, payload.parent_id)
    data = payload.model_dump()
    if data["order_index"] is None:
        data["order_index"] = _next_order_index(db, project.id, payload.parent_id)
    node = OutlineNode(project_id=project.id, **data)
    db.add(node)
    db.commit()
    db.refresh(node)
    return node


@router.patch("/{node_id}", response_model=OutlineNodeOut)
def update_outline_node(
    node_id: str,
    payload: OutlineNodeUpdate,
    project: Project = Depends(get_project),
    db: Session = Depends(get_db),
) -> OutlineNode:
    node = db.get(OutlineNode, node_id)
    if node is None or node.project_id != project.id:
        raise DomainError("outline_node_not_found", "大纲节点不存在", 404)
    data = payload.model_dump(exclude_unset=True)
    version = data.pop("version")
    if node.version != version:
        raise DomainError(
            "version_conflict",
            "大纲节点已被修改，请刷新后重试",
            409,
            {"current_version": node.version},
        )
    if "parent_id" in data:
        validate_outline_parent(db, project.id, node.id, data["parent_id"])
    for key, value in data.items():
        setattr(node, key, value)
    node.version += 1
    db.commit()
    db.refresh(node)
    return node


@router.delete("/{node_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_outline_node(
    node_id: str,
    project: Project = Depends(get_project),
    db: Session = Depends(get_db),
) -> None:
    node = db.get(OutlineNode, node_id)
    if node is None or node.project_id != project.id:
        raise DomainError("outline_node_not_found", "大纲节点不存在", 404)
    children = db.scalars(select(OutlineNode.id).where(OutlineNode.parent_id == node.id)).all()
    if children:
        raise DomainError(
            "outline_has_children",
            "请先删除或移动子节点",
            409,
            {"children": list(children)},
        )
    chapter = db.scalar(select(Chapter.id).where(Chapter.outline_node_id == node.id))
    if chapter:
        raise DomainError(
            "outline_has_chapter",
            "该大纲节点已有关联章节，请先删除章节",
            409,
            {"chapter_id": chapter},
        )
    db.delete(node)
    db.commit()
