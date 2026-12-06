from fastapi import APIRouter, Depends, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.db import get_db
from app.errors import DomainError
from app.models import Event, EventEntity, Project
from app.routers.projects import get_project
from app.schemas.event import EventCreate, EventOut, EventUpdate
from app.services.validation import (
    validate_event_outline_node,
    validate_event_participants,
    validate_event_time,
    validate_location,
)

router = APIRouter(prefix="/api/projects/{project_id}/events", tags=["events"])


def _next_narrative_order(db: Session, project_id: str) -> float:
    current = db.scalar(select(func.max(Event.narrative_order)).where(Event.project_id == project_id))
    return float(current or 0.0) + 1.0


@router.post("", response_model=EventOut, status_code=status.HTTP_201_CREATED)
def create_event(
    payload: EventCreate,
    project: Project = Depends(get_project),
    db: Session = Depends(get_db),
) -> Event:
    start, end = validate_event_time(payload.time_precision, payload.time_sort_start, payload.time_sort_end)
    if payload.location_id:
        validate_location(db, project.id, payload.location_id)
    validate_event_outline_node(db, project.id, payload.outline_node_id)
    validate_event_participants(db, project.id, payload.participants)

    data = payload.model_dump(exclude={"participants"})
    data["time_sort_start"] = start
    data["time_sort_end"] = end
    if data["narrative_order"] is None:
        data["narrative_order"] = _next_narrative_order(db, project.id)
    event = Event(project_id=project.id, **data)
    for participant in payload.participants:
        event.participants.append(
            EventEntity(
                entity_id=participant.entity_id,
                role=participant.role,
                note=participant.note,
            )
        )
    db.add(event)
    db.commit()
    db.refresh(event)
    return event


@router.patch("/{event_id}", response_model=EventOut)
def update_event(
    event_id: str,
    payload: EventUpdate,
    project: Project = Depends(get_project),
    db: Session = Depends(get_db),
) -> Event:
    event = db.get(Event, event_id)
    if event is None or event.project_id != project.id:
        raise DomainError("event_not_found", "事件不存在", 404)
    data = payload.model_dump(exclude_unset=True)
    version = data.pop("version")
    if event.version != version:
        raise DomainError(
            "version_conflict",
            "事件已被修改，请刷新后重试",
            409,
            {"current_version": event.version},
        )

    participants = data.pop("participants", None)
    precision = data.get("time_precision", event.time_precision)
    start = data.get("time_sort_start", event.time_sort_start)
    end = data.get("time_sort_end", event.time_sort_end)
    start, end = validate_event_time(precision, start, end)
    data["time_sort_start"] = start
    data["time_sort_end"] = end

    if data.get("location_id"):
        validate_location(db, project.id, data["location_id"])
    if "outline_node_id" in data:
        validate_event_outline_node(db, project.id, data["outline_node_id"])
    if participants is not None:
        validate_event_participants(db, project.id, payload.participants or [])
        event.participants.clear()
        for participant in payload.participants or []:
            event.participants.append(
                EventEntity(
                    entity_id=participant.entity_id,
                    role=participant.role,
                    note=participant.note,
                )
            )

    for key, value in data.items():
        setattr(event, key, value)
    event.version += 1
    db.commit()
    db.refresh(event)
    return event


@router.delete("/{event_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_event(
    event_id: str,
    project: Project = Depends(get_project),
    db: Session = Depends(get_db),
) -> None:
    event = db.get(Event, event_id)
    if event is None or event.project_id != project.id:
        raise DomainError("event_not_found", "事件不存在", 404)
    db.delete(event)
    db.commit()
