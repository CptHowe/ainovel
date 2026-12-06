from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field

from app.schemas.entity import EntityStatus


class RelationBase(BaseModel):
    source_id: str
    target_id: str
    type: str = Field(min_length=1, max_length=40)
    label: str = Field(default="", max_length=120)
    description: str = ""
    attributes_json: dict[str, Any] = Field(default_factory=dict)
    directed: bool = False
    strength: int = Field(default=3, ge=1, le=5)
    status: EntityStatus = "draft"


class RelationCreate(RelationBase):
    pass


class RelationUpdate(BaseModel):
    version: int = Field(ge=1)
    source_id: str | None = None
    target_id: str | None = None
    type: str | None = Field(default=None, min_length=1, max_length=40)
    label: str | None = Field(default=None, max_length=120)
    description: str | None = None
    attributes_json: dict[str, Any] | None = None
    directed: bool | None = None
    strength: int | None = Field(default=None, ge=1, le=5)
    status: EntityStatus | None = None


class RelationOut(RelationBase):
    model_config = ConfigDict(from_attributes=True)

    id: str
    project_id: str
    version: int
    created_at: datetime
    updated_at: datetime
