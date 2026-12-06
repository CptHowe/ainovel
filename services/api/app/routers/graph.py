from typing import Literal

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.db import get_db
from app.models import Project
from app.routers.projects import get_project
from app.schemas.entity import EntityStatus, EntityType
from app.schemas.graph import GraphOut, GraphView, LayoutIn, LayoutOut
from app.services.graph_service import build_graph, save_layout

router = APIRouter(prefix="/api/projects/{project_id}/graph", tags=["graph"])


@router.get("", response_model=GraphOut)
def get_graph(
    view: GraphView = "timeline",
    sort: Literal["story", "narrative"] = "story",
    entity_type: EntityType | None = None,
    relation_type: str | None = None,
    status: EntityStatus | None = None,
    character_id: str | None = None,
    location_id: str | None = None,
    volume_id: str | None = None,
    min_importance: int = 0,
    project: Project = Depends(get_project),
    db: Session = Depends(get_db),
) -> GraphOut:
    return build_graph(
        db,
        project.id,
        view=view,
        sort=sort,
        entity_type=entity_type,
        relation_type=relation_type,
        status=status,
        character_id=character_id,
        location_id=location_id,
        volume_id=volume_id,
        min_importance=min_importance,
    )


@router.put("/layout", response_model=LayoutOut)
def save_graph_layout(
    payload: LayoutIn,
    project: Project = Depends(get_project),
    db: Session = Depends(get_db),
) -> LayoutOut:
    return save_layout(db, project.id, payload.view, payload.items)
