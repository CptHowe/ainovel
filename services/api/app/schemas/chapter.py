from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field

from app.schemas.patch import PatchOut
from app.writing.schemas import StyleGuide


class ChapterCreate(BaseModel):
    outline_node_id: str
    target_words: int | None = Field(default=None, ge=800, le=12000)


class ChapterUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=200)
    target_words: int | None = Field(default=None, ge=800, le=12000)
    style_guide: StyleGuide | None = None
    summary: str | None = None


class SceneInput(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    goal: str = ""
    conflict: str = ""
    turn: str = ""
    pov_entity_id: str | None = None
    pov_name: str = ""
    location_id: str | None = None
    location_name: str = ""
    beats: list[str] = Field(default_factory=list)
    estimated_words: int | None = Field(default=None, ge=100, le=5000)


class PlanIn(BaseModel):
    scenes: list[SceneInput] = Field(min_length=1, max_length=8)


class ChapterOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    project_id: str
    outline_node_id: str
    title: str
    summary: str
    status: str
    target_words: int | None
    style_guide_json: dict
    approved_version_id: str | None
    created_at: datetime
    updated_at: datetime


class SceneOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    chapter_id: str
    order_index: float
    title: str
    goal: str
    conflict: str
    turn: str
    pov_entity_id: str | None
    pov_name: str
    location_id: str | None
    location_name: str
    beats_json: list
    estimated_words: int | None


class VersionSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    chapter_id: str
    version: int
    word_count: int
    status: str
    created_at: datetime


class ChapterDetail(BaseModel):
    chapter: ChapterOut
    scenes: list[SceneOut]
    versions: list[VersionSummary]
    active_run_id: str | None
    latest_patch: PatchOut | None


class VersionDetail(VersionSummary):
    content: str
    plan_json: dict
    review_json: dict
    metrics_json: dict


class VersionUpdate(BaseModel):
    content: str = Field(min_length=1)


class ApproveIn(BaseModel):
    acknowledge_warnings: bool = False


class ApproveOut(BaseModel):
    version: VersionDetail
    chapter_status: str
    warnings: list[str] = Field(default_factory=list)
