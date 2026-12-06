from pydantic import BaseModel, ConfigDict, ValidationError
from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.errors import DomainError
from app.models import Entity, Event, EventEntity, Relation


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
    return {
        "relations": list(relations),
        "events_as_location": list(locations),
        "event_participants": list(participants),
    }
