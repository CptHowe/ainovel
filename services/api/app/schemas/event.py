from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from app.schemas.entity import EntityStatus

TimePrecision = Literal["year", "month", "day", "fuzzy", "unknown"]
ParticipantRole = Literal["protagonist", "participant", "witness"]


class EventParticipantIn(BaseModel):
    entity_id: str
    role: ParticipantRole = "participant"
    note: str = ""


class EventParticipantOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    entity_id: str
    role: str
    note: str


class EventBase(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    summary: str = ""
    time_label: str = Field(default="", max_length=120)
    time_sort_start: float | None = None
    time_sort_end: float | None = None
    time_precision: TimePrecision = "fuzzy"
    narrative_order: float | None = None
    location_id: str | None = None
    outline_node_id: str | None = None
    importance: int = Field(default=3, ge=1, le=5)
    status: EntityStatus = "draft"


class EventCreate(EventBase):
    participants: list[EventParticipantIn] = Field(default_factory=list)


class EventUpdate(BaseModel):
    version: int = Field(ge=1)
    title: str | None = Field(default=None, min_length=1, max_length=200)
    summary: str | None = None
    time_label: str | None = Field(default=None, max_length=120)
    time_sort_start: float | None = None
    time_sort_end: float | None = None
    time_precision: TimePrecision | None = None
    narrative_order: float | None = None
    location_id: str | None = None
    outline_node_id: str | None = None
    importance: int | None = Field(default=None, ge=1, le=5)
    status: EntityStatus | None = None
    participants: list[EventParticipantIn] | None = None


class EventOut(EventBase):
    model_config = ConfigDict(from_attributes=True)

    id: str
    project_id: str
    narrative_order: float
    version: int
    participants: list[EventParticipantOut] = Field(default_factory=list)
    created_at: datetime
    updated_at: datetime
