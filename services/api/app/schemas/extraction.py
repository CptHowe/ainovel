from typing import Any

from pydantic import BaseModel, Field

from app.schemas.entity import EntityType


class ExtractionIn(BaseModel):
    text: str = Field(min_length=1, max_length=20000)


class ExtractedEntity(BaseModel):
    type: EntityType
    name: str = Field(min_length=1, max_length=120)
    aliases: list[str] = Field(default_factory=list)
    summary: str = ""
    attributes: dict[str, Any] = Field(default_factory=dict)


class ExtractedRelation(BaseModel):
    source: str = Field(min_length=1, max_length=120)
    target: str = Field(min_length=1, max_length=120)
    type: str = Field(default="related", min_length=1, max_length=40)
    label: str = Field(default="", max_length=120)
    description: str = ""
    directed: bool = True
    strength: int = Field(default=3, ge=1, le=5)


class BibleExtraction(BaseModel):
    title: str = Field(default="", max_length=200)
    genre: str = Field(default="", max_length=80)
    theme: str = ""
    tone: str = ""
    pov: str = ""
    synopsis: str = ""
    entities: list[ExtractedEntity] = Field(default_factory=list)
    relations: list[ExtractedRelation] = Field(default_factory=list)


class ProjectExtractionPreview(BibleExtraction):
    skipped_entities: int = 0
    skipped_relations: int = 0


class ExtractionMergeOut(BaseModel):
    project_id: str
    added_entities: int
    added_relations: int
    skipped_entities: int
    skipped_relations: int
    updated_fields: list[str] = Field(default_factory=list)
