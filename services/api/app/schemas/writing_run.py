from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field

from app.schemas.patch import PatchOut


class RunCreate(BaseModel):
    instructions: str = Field(default="", max_length=4000)
    target_words: int | None = Field(default=None, ge=800, le=12000)
    max_revision_rounds: int = Field(default=2, ge=0, le=2)
    context_budget: int = Field(default=12000, ge=6000, le=20000)


class StepOut(BaseModel):
    seq: int
    stage: str
    agent: str
    status: str
    summary: str
    error: str | None
    started_at: datetime | None
    finished_at: datetime | None


class RunOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    project_id: str
    chapter_id: str
    status: str
    stage: str
    progress: int
    instructions: str
    config_json: dict
    error_code: str | None
    error_message: str | None
    retry_of: str | None
    cancel_requested: bool
    started_at: datetime | None
    finished_at: datetime | None
    created_at: datetime
    updated_at: datetime


class RunDetail(RunOut):
    steps: list[StepOut] = Field(default_factory=list)
    patch: PatchOut | None = None
