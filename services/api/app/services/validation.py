from pydantic import BaseModel, ConfigDict, ValidationError
from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.errors import DomainError
from app.models import Entity, Event, EventEntity, OutlineNode, Relation, Scene


class CharacterAttributes(BaseModel):
    model_config = ConfigDict(extra="forbid")
    gender: str = ""
    age: str = ""
    appearance: str = ""
    personality: str = ""
    goal: str = ""
    fear: str = ""
    arc: str = ""
    current_state: str = ""


class LocationAttributes(BaseModel):
    model_config = ConfigDict(extra="forbid")
    region: str = ""
    terrain: str = ""
    climate: str = ""
    population: str = ""
    controlling_faction: str = ""
    coordinates: str = ""


class FactionAttributes(BaseModel):
    model_config = ConfigDict(extra="forbid")
    goal: str = ""
    ideology: str = ""
    leader: str = ""
    size: str = ""
    allies: str = ""


class ItemAttributes(BaseModel):
    model_config = ConfigDict(extra="forbid")
    item_type: str = ""
    abilities: str = ""
    cost: str = ""
    owner: str = ""


class RuleAttributes(BaseModel):
    model_config = ConfigDict(extra="forbid")
    content: str = ""
    scope: str = ""
    exceptions: str = ""
    cost: str = ""


class ConceptAttributes(BaseModel):
    model_config = ConfigDict(extra="forbid")
    history: str = ""
    legend: str = ""
    taboo: str = ""
    disputed_versions: str = ""


ATTRIBUTE_MODELS: dict[str, type[BaseModel]] = {
    "character": CharacterAttributes,
    "location": LocationAttributes,
    "faction": FactionAttributes,
    "item": ItemAttributes,
    "rule": RuleAttributes,
    "concept": ConceptAttributes,
}


def normalize_attributes(entity_type: str, attributes: dict) -> dict:
    model = ATTRIBUTE_MODELS[entity_type]
    known_keys = set(model.model_fields)
    known = {key: value for key, value in attributes.items() if key in known_keys}
    extra = dict(attributes.get("extra") or {})
    extra.update(
        {key: value for key, value in attributes.items() if key not in known_keys and key != "extra"}
    )
    try:
        validated = model.model_validate(known).model_dump()
    except ValidationError as exc:
        raise DomainError(
            "invalid_attributes",
            f"属性校验失败: {exc.errors()[0]['msg']}",
            422,
        ) from exc
    if extra:
        validated["extra"] = extra
    return validated


def ensure_unique_entity(
    db: Session,
    project_id: str,
    entity_type: str,
    name: str,
    exclude_id: str | None = None,
) -> None:
    stmt = select(Entity.id).where(
        Entity.project_id == project_id,
        Entity.type == entity_type,
        Entity.name == name,
    )
    if exclude_id is not None:
        stmt = stmt.where(Entity.id != exclude_id)
    if db.scalar(stmt) is not None:
        raise DomainError("duplicate_entity", f"{name} 已存在", 409)


def get_entity_or_fail(db: Session, project_id: str, entity_id: str) -> Entity:
    entity = db.get(Entity, entity_id)
    if entity is None or entity.project_id != project_id:
        raise DomainError("invalid_reference", "实体不存在或不属于本项目", 422)
    return entity


def validate_relation_endpoints(
    db: Session,
    project_id: str,
    source_id: str,
    target_id: str,
    relation_type: str,
) -> None:
    if source_id == target_id:
        raise DomainError("self_relation", "关系两端不能是同一实体", 422)
    source = get_entity_or_fail(db, project_id, source_id)
    target = get_entity_or_fail(db, project_id, target_id)
    if relation_type == "route" and (source.type != "location" or target.type != "location"):
        raise DomainError("invalid_route", "route 关系两端必须是地点", 422)


def entity_references(db: Session, entity_id: str) -> dict[str, list[str]]:
    relations = db.scalars(
        select(Relation.id).where(or_(Relation.source_id == entity_id, Relation.target_id == entity_id))
    ).all()
    locations = db.scalars(select(Event.id).where(Event.location_id == entity_id)).all()
    participants = db.scalars(select(EventEntity.event_id).where(EventEntity.entity_id == entity_id)).all()
    scenes = db.scalars(
        select(Scene.chapter_id).where(
            (Scene.pov_entity_id == entity_id) | (Scene.location_id == entity_id)
        )
    ).all()
    return {
        "relations": list(relations),
        "events_as_location": list(locations),
        "event_participants": list(participants),
        "scenes": list(scenes),
    }


def validate_event_time(
    precision: str,
    start: float | None,
    end: float | None,
) -> tuple[float | None, float | None]:
    if precision == "unknown":
        return None, None
    if start is None:
        raise DomainError("missing_time_sort", "已知精度事件必须提供 time_sort_start", 422)
    if end is not None and start > end:
        raise DomainError("invalid_time_range", "time_sort_start 不能大于 time_sort_end", 422)
    return start, end


def validate_location(db: Session, project_id: str, location_id: str) -> Entity:
    entity = get_entity_or_fail(db, project_id, location_id)
    if entity.type != "location":
        raise DomainError("invalid_location_type", "事件地点必须是 location 实体", 422)
    return entity


def validate_event_participants(
    db: Session,
    project_id: str,
    participants: list,
) -> None:
    for participant in participants:
        entity = get_entity_or_fail(db, project_id, participant.entity_id)
        if entity.type not in ("character", "faction"):
            raise DomainError(
                "invalid_participant_type",
                "事件参与者必须是 character 或 faction",
                422,
            )


def validate_event_outline_node(
    db: Session,
    project_id: str,
    outline_node_id: str | None,
) -> None:
    if outline_node_id is None:
        return
    node = db.get(OutlineNode, outline_node_id)
    if node is None or node.project_id != project_id:
        raise DomainError(
            "invalid_outline_node",
            "事件归属的大纲节点不存在或不属于本项目",
            422,
        )


def validate_outline_parent(
    db: Session,
    project_id: str,
    node_id: str | None,
    parent_id: str | None,
) -> None:
    if parent_id is None:
        return
    parent = db.get(OutlineNode, parent_id)
    if parent is None or parent.project_id != project_id:
        raise DomainError("invalid_outline_parent", "父节点不存在或不属于本项目", 422)
    seen: set[str] = set()
    current: OutlineNode | None = parent
    while current is not None:
        if current.id == node_id or current.id in seen:
            raise DomainError("outline_cycle", "大纲父子关系不能形成环", 409)
        seen.add(current.id)
        current = db.get(OutlineNode, current.parent_id) if current.parent_id else None
