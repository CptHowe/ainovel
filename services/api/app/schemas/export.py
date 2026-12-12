from datetime import datetime
from typing import Literal

from pydantic import BaseModel

ExportFormat = Literal["markdown", "json"]


class ExportIn(BaseModel):
    format: ExportFormat = "markdown"


class ExportOut(BaseModel):
    format: str
    path: str
    bytes: int


class ExportFileOut(BaseModel):
    name: str
    bytes: int
    modified_at: datetime
