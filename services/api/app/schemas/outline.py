from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

OutlineKind = Literal["act", "volume", "chapter", "scene"]
OutlineStatus = Literal["planned", "drafting", "done", "cut"]


class OutlineNodeCreate(BaseModel):
    parent_id: str | None = None
    kind: OutlineKind
    title: str = Field(min_length=1, max_length=200)
    summary: str = ""
    order_index: float | None = None
    status: OutlineStatus = "planned"


class OutlineNodeUpdate(BaseModel):
    version: int = Field(ge=1)
    parent_id: str | None = None
    kind: OutlineKind | None = None
    title: str | None = Field(default=None, min_length=1, max_length=200)
    summary: str | None = None
    order_index: float | None = None
    status: OutlineStatus | None = None


class OutlineNodeOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    project_id: str
    parent_id: str | None
    kind: str
    title: str
    summary: str
    order_index: float
    status: str
    version: int
    created_at: datetime
    updated_at: datetime
