from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.models import Entity, Event, OutlineNode, Project, Relation
from app.schemas.bible import BibleOut, Completeness, CompletenessSection
from app.schemas.entity import EntityOut
from app.schemas.event import EventOut
from app.schemas.outline import OutlineNodeOut
from app.schemas.project import ProjectOut
from app.schemas.relation import RelationOut

META_FIELDS = ["title", "genre", "theme", "tone", "pov", "synopsis"]
SECTION_LABELS = {
    "meta": "项目元信息",
    "characters": "人物",
    "locations": "地点",
    "factions": "势力",
    "world": "世界观",
    "relations": "关系",
    "events": "事件",
    "outline": "大纲",
}


def _ratio(count: int, target: int) -> float:
    return round(min(count, target) / target, 4)


def compute_completeness(
    project: Project,
    entities: list[Entity],
    relations: list[Relation],
    events: list[Event],
    outline: list[OutlineNode],
) -> Completeness:
    counts: dict[str, int] = {}
    for entity in entities:
        counts[entity.type] = counts.get(entity.type, 0) + 1

    meta_score = round(sum(1 for field in META_FIELDS if getattr(project, field)) / len(META_FIELDS), 4)
    scores = {
        "meta": meta_score,
        "characters": _ratio(counts.get("character", 0), 3),
        "locations": _ratio(counts.get("location", 0), 2),
        "factions": _ratio(counts.get("faction", 0), 2),
        "world": _ratio(counts.get("item", 0) + counts.get("rule", 0) + counts.get("concept", 0), 3),
        "relations": _ratio(len(relations), 3),
        "events": _ratio(len(events), 5),
        "outline": _ratio(len(outline), 3),
    }
    sections = [
        CompletenessSection(
            key=key,
            label=SECTION_LABELS[key],
            score=score,
            done=score >= 1.0,
        )
        for key, score in scores.items()
    ]
    overall = int(round(sum(scores.values()) / len(scores) * 100))
    return Completeness(overall=overall, sections=sections)


def get_bible(db: Session, project: Project) -> BibleOut:
    entities = list(
        db.scalars(
            select(Entity).where(Entity.project_id == project.id).order_by(Entity.type, Entity.name)
        ).all()
    )
    relations = list(
        db.scalars(
            select(Relation).where(Relation.project_id == project.id).order_by(Relation.created_at)
        ).all()
    )
    events = list(
        db.scalars(
            select(Event)
            .options(selectinload(Event.participants))
            .where(Event.project_id == project.id)
            .order_by(Event.narrative_order)
        ).all()
    )
    outline = list(
        db.scalars(
            select(OutlineNode)
            .where(OutlineNode.project_id == project.id)
            .order_by(OutlineNode.parent_id, OutlineNode.order_index)
        ).all()
    )
    return BibleOut(
        project=ProjectOut.model_validate(project),
        entities=[EntityOut.model_validate(item) for item in entities],
        relations=[RelationOut.model_validate(item) for item in relations],
        events=[EventOut.model_validate(item) for item in events],
        outline=[OutlineNodeOut.model_validate(item) for item in outline],
        completeness=compute_completeness(project, entities, relations, events, outline),
    )
