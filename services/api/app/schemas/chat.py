from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

from app.schemas.patch import PatchOut

ChatMode = Literal["guided", "free"]
MessageRole = Literal["user", "assistant", "tool"]


class SessionCreate(BaseModel):
    mode: ChatMode = "guided"
    title: str = Field(default="新对话", max_length=200)


class SessionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    project_id: str
    mode: str
    current_step: str
    title: str
    archived: bool
    created_at: datetime
    updated_at: datetime


class SessionPatch(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=200)
    archived: bool | None = None


class MessageIn(BaseModel):
    content: str = Field(min_length=1, max_length=8000)


class MessageOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    session_id: str
    role: str
    content: str
    tool_calls_json: list[Any] | None
    patch_id: str | None
    created_at: datetime
    updated_at: datetime


class SessionDetail(SessionOut):
    messages: list[MessageOut] = Field(default_factory=list)
    pending_patch: PatchOut | None = None
