from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

PatchOp = Literal["create", "update", "delete"]
PatchKind = Literal["entity", "relation", "event", "outline_node"]
PatchItemStatus = Literal["pending", "accepted", "rejected", "failed"]
PatchStatus = Literal["pending", "accepted", "rejected", "partial"]


class PatchItemProposal(BaseModel):
    op: PatchOp
    kind: PatchKind
    target_id: str | None = None
    base_version: int | None = None
    payload: dict[str, Any] = Field(default_factory=dict)

    @model_validator(mode="after")
    def validate_shape(self) -> "PatchItemProposal":
        if self.op in ("update", "delete") and not self.target_id:
            raise ValueError(f"{self.op} 必须提供 target_id")
        if self.op == "update" and self.base_version is None:
            raise ValueError("update 必须提供 base_version")
        if self.op == "create" and self.target_id:
            raise ValueError("create 不应提供 target_id")
        return self


class PatchProposal(BaseModel):
    summary: str = Field(min_length=1, max_length=500)
    items: list[PatchItemProposal] = Field(min_length=1, max_length=50)


class PatchAcceptIn(BaseModel):
    item_ids: list[str] = Field(default_factory=list)


class PatchRejectIn(BaseModel):
    item_ids: list[str] = Field(default_factory=list)


class PatchItemOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    patch_id: str
    op: str
    kind: str
    target_id: str | None
    base_version: int | None
    payload_json: dict[str, Any]
    before_json: dict[str, Any] | None
    status: str
    error: str | None
    created_at: datetime
    updated_at: datetime


class PatchOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    project_id: str
    session_id: str | None
    message_id: str | None
    source: str = "chat"
    run_id: str | None = None
    summary: str
    status: str
    resolved_at: datetime | None
    items: list[PatchItemOut] = Field(default_factory=list)
    created_at: datetime
    updated_at: datetime
