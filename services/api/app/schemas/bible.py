from pydantic import BaseModel

from app.schemas.entity import EntityOut
from app.schemas.event import EventOut
from app.schemas.outline import OutlineNodeOut
from app.schemas.project import ProjectOut
from app.schemas.relation import RelationOut


class CompletenessSection(BaseModel):
    key: str
    label: str
    score: float
    done: bool


class Completeness(BaseModel):
    overall: int
    sections: list[CompletenessSection]


class BibleOut(BaseModel):
    project: ProjectOut
    entities: list[EntityOut]
    relations: list[RelationOut]
    events: list[EventOut]
    outline: list[OutlineNodeOut]
    completeness: Completeness
