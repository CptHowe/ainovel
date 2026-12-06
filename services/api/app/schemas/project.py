from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class ProjectCreate(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    genre: str = Field(default="", max_length=80)
    target_words: int | None = Field(default=None, ge=0)
    theme: str = ""
    tone: str = ""
    pov: str = ""
    synopsis: str = ""


class ProjectUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=200)
    genre: str | None = Field(default=None, max_length=80)
    target_words: int | None = Field(default=None, ge=0)
    theme: str | None = None
    tone: str | None = None
    pov: str | None = None
    synopsis: str | None = None


class ProjectOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    title: str
    genre: str
    target_words: int | None
    theme: str
    tone: str
    pov: str
    synopsis: str
    created_at: datetime
    updated_at: datetime
