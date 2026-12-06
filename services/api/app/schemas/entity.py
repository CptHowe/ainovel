from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

EntityType = Literal["character", "location", "faction", "item", "rule", "concept"]
EntityStatus = Literal["draft", "confirmed"]


class EntityBase(BaseModel):
    type: EntityType
    name: str = Field(min_length=1, max_length=120)
    aliases_json: list[str] = Field(default_factory=list)
    summary: str = ""
    attributes_json: dict[str, Any] = Field(default_factory=dict)
    status: EntityStatus = "draft"


class EntityCreate(EntityBase):
    pass


class EntityUpdate(BaseModel):
    version: int = Field(ge=1)
    type: EntityType | None = None
    name: str | None = Field(default=None, min_length=1, max_length=120)
    aliases_json: list[str] | None = None
    summary: str | None = None
    attributes_json: dict[str, Any] | None = None
    status: EntityStatus | None = None


class EntityOut(EntityBase):
    model_config = ConfigDict(from_attributes=True)

    id: str
    project_id: str
    version: int
    created_at: datetime
    updated_at: datetime
