from typing import Any

from pydantic import BaseModel, ValidationError
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.errors import DomainError
from app.models import (
    Entity,
    Event,
    EventEntity,
    OutlineNode,
    PatchItem,
    ProposedPatch,
    Relation,
    utcnow,
)
from app.schemas.entity import EntityCreate, EntityOut
from app.schemas.event import EventCreate, EventOut
from app.schemas.outline import OutlineNodeCreate, OutlineNodeOut
from app.schemas.relation import RelationCreate, RelationOut
from app.services.validation import (
    ensure_unique_entity,
    entity_references,
    normalize_attributes,
    validate_event_outline_node,
    validate_event_participants,
    validate_event_time,
    validate_location,
    validate_outline_parent,
    validate_relation_endpoints,
)

ENTITY_FIELDS = ("type", "name", "aliases_json", "summary", "attributes_json", "status")
RELATION_FIELDS = (
    "source_id",
    "target_id",
    "type",
    "label",
    "description",
    "attributes_json",
    "directed",
    "strength",
    "status",
)
EVENT_FIELDS = (
    "title",
    "summary",
    "time_label",
    "time_sort_start",
    "time_sort_end",
    "time_precision",
    "narrative_order",
    "location_id",
    "outline_node_id",
    "importance",
    "status",
)
OUTLINE_FIELDS = ("parent_id", "kind", "title", "summary", "order_index", "status")

MODEL_BY_KIND = {
    "entity": Entity,
    "relation": Relation,
    "event": Event,
    "outline_node": OutlineNode,
}
SNAPSHOT_BY_KIND = {
    "entity": EntityOut,
    "relation": RelationOut,
    "event": EventOut,
    "outline_node": OutlineNodeOut,
}


def _parse(model: type[BaseModel], payload: dict[str, Any]) -> Any:
    try:
        return model.model_validate(payload)
    except ValidationError as exc:
        first = exc.errors()[0]
        raise DomainError("invalid_payload", f"payload 校验失败: {first['msg']}", 422) from exc


def _next_narrative_order(db: Session, project_id: str) -> float:
    current = db.scalar(
        select(func.max(Event.narrative_order)).where(Event.project_id == project_id)
    )
    return float(current or 0.0) + 1.0


def _next_order_index(db: Session, project_id: str, parent_id: str | None) -> float:
    current = db.scalar(
        select(func.max(OutlineNode.order_index)).where(
            OutlineNode.project_id == project_id,
            OutlineNode.parent_id == parent_id,
        )
    )
    return float(current or 0.0) + 1.0


def _snapshot(kind: str, obj: Any) -> dict[str, Any]:
    model = SNAPSHOT_BY_KIND[kind]
    return model.model_validate(obj).model_dump(mode="json")


def _target(db: Session, patch: ProposedPatch, item: PatchItem) -> Any:
    model = MODEL_BY_KIND[item.kind]
    obj = db.get(model, item.target_id) if item.target_id else None
    if obj is None or obj.project_id != patch.project_id:
        raise DomainError("target_not_found", "目标不存在或不属于本项目", 404)
    return obj


def _build_event(db: Session, project_id: str, body: EventCreate) -> Event:
    start, end = validate_event_time(
        body.time_precision, body.time_sort_start, body.time_sort_end
    )
    if body.location_id:
        validate_location(db, project_id, body.location_id)
    validate_event_outline_node(db, project_id, body.outline_node_id)
    validate_event_participants(db, project_id, body.participants)
    data = body.model_dump(exclude={"participants"})
    data["time_sort_start"] = start
    data["time_sort_end"] = end
    if data["narrative_order"] is None:
        data["narrative_order"] = _next_narrative_order(db, project_id)
    event = Event(project_id=project_id, **data)
    for participant in body.participants:
        event.participants.append(
            EventEntity(
                entity_id=participant.entity_id,
                role=participant.role,
                note=participant.note,
            )
        )
    return event


def _create(db: Session, patch: ProposedPatch, item: PatchItem) -> None:
    payload = item.payload_json
    if item.kind == "entity":
        body = _parse(EntityCreate, payload)
        ensure_unique_entity(db, patch.project_id, body.type, body.name)
        data = body.model_dump()
        data["attributes_json"] = normalize_attributes(body.type, body.attributes_json)
        db.add(Entity(project_id=patch.project_id, **data))
        return
    if item.kind == "relation":
        body = _parse(RelationCreate, payload)
        validate_relation_endpoints(
            db, patch.project_id, body.source_id, body.target_id, body.type
        )
        db.add(Relation(project_id=patch.project_id, **body.model_dump()))
        return
    if item.kind == "event":
        body = _parse(EventCreate, payload)
        db.add(_build_event(db, patch.project_id, body))
        return
    body = _parse(OutlineNodeCreate, payload)
    validate_outline_parent(db, patch.project_id, None, body.parent_id)
    data = body.model_dump()
    if data["order_index"] is None:
        data["order_index"] = _next_order_index(db, patch.project_id, body.parent_id)
    db.add(OutlineNode(project_id=patch.project_id, **data))


def _update(db: Session, patch: ProposedPatch, item: PatchItem) -> None:
    obj = _target(db, patch, item)
    if item.base_version is None or obj.version != item.base_version:
        raise DomainError(
            "version_conflict",
            "目标已被修改，请重新生成或手动合并",
            409,
            {"current_version": obj.version, "target_id": item.target_id},
        )
    item.before_json = _snapshot(item.kind, obj)
    payload = item.payload_json

    if item.kind == "entity":
        merged = {field: getattr(obj, field) for field in ENTITY_FIELDS}
        merged.update(payload)
        body = _parse(EntityCreate, merged)
        ensure_unique_entity(db, patch.project_id, body.type, body.name, exclude_id=obj.id)
        attributes = normalize_attributes(body.type, body.attributes_json)
        for field in ENTITY_FIELDS:
            setattr(obj, field, getattr(body, field))
        obj.attributes_json = attributes
    elif item.kind == "relation":
        merged = {field: getattr(obj, field) for field in RELATION_FIELDS}
        merged.update(payload)
        body = _parse(RelationCreate, merged)
        validate_relation_endpoints(
            db, patch.project_id, body.source_id, body.target_id, body.type
        )
        for field in RELATION_FIELDS:
            setattr(obj, field, getattr(body, field))
    elif item.kind == "event":
        payload_data = dict(payload)
        participants = payload_data.pop(
            "participants",
            [
                {"entity_id": participant.entity_id, "role": participant.role, "note": participant.note}
                for participant in obj.participants
            ],
        )
        merged = {field: getattr(obj, field) for field in EVENT_FIELDS}
        merged.update(payload_data)
        merged["participants"] = participants
        body = _parse(EventCreate, merged)
        start, end = validate_event_time(
            body.time_precision, body.time_sort_start, body.time_sort_end
        )
        if body.location_id:
            validate_location(db, patch.project_id, body.location_id)
        validate_event_outline_node(db, patch.project_id, body.outline_node_id)
        validate_event_participants(db, patch.project_id, body.participants)
        obj.participants.clear()
        for participant in body.participants:
            obj.participants.append(
                EventEntity(
                    entity_id=participant.entity_id,
                    role=participant.role,
                    note=participant.note,
                )
            )
        for field in EVENT_FIELDS:
            setattr(obj, field, getattr(body, field))
        obj.time_sort_start = start
        obj.time_sort_end = end
    else:
        merged = {field: getattr(obj, field) for field in OUTLINE_FIELDS}
        merged.update(payload)
        body = _parse(OutlineNodeCreate, merged)
        validate_outline_parent(db, patch.project_id, obj.id, body.parent_id)
        for field in OUTLINE_FIELDS:
            setattr(obj, field, getattr(body, field))

    obj.version += 1


def _delete(db: Session, patch: ProposedPatch, item: PatchItem) -> None:
    obj = _target(db, patch, item)
    if item.base_version is not None and obj.version != item.base_version:
        raise DomainError(
            "version_conflict",
            "目标已被修改，请重新生成或手动合并",
            409,
            {"current_version": obj.version, "target_id": item.target_id},
        )
    item.before_json = _snapshot(item.kind, obj)
    if item.kind == "entity":
        references = entity_references(db, obj.id)
        if any(references.values()):
            raise DomainError(
                "entity_referenced",
                "实体仍被关系或事件引用，请先解除引用",
                409,
                {"references": references},
            )
    if item.kind == "outline_node":
        children = db.scalars(
            select(OutlineNode.id).where(OutlineNode.parent_id == obj.id)
        ).all()
        if children:
            raise DomainError(
                "outline_has_children",
                "请先删除或移动子节点",
                409,
                {"children": list(children)},
            )
    db.delete(obj)


def _apply(db: Session, patch: ProposedPatch, item: PatchItem) -> None:
    if item.op == "create":
        _create(db, patch, item)
    elif item.op == "update":
        _update(db, patch, item)
    elif item.op == "delete":
        _delete(db, patch, item)
    else:
        raise DomainError("invalid_op", f"不支持的 op: {item.op}", 422)


def _refresh_status(db: Session, patch: ProposedPatch) -> None:
    statuses = [item.status for item in patch.items]
    if "pending" in statuses or "failed" in statuses:
        patch.status = (
            "partial" if ("accepted" in statuses or "rejected" in statuses) else "pending"
        )
        patch.resolved_at = None
        return
    if all(status == "accepted" for status in statuses):
        patch.status = "accepted"
    elif all(status == "rejected" for status in statuses):
        patch.status = "rejected"
    else:
        patch.status = "partial"
    patch.resolved_at = utcnow()


def accept_patch(db: Session, patch_id: str, item_ids: list[str]) -> ProposedPatch:
    patch = db.get(ProposedPatch, patch_id)
    if patch is None:
        raise DomainError("patch_not_found", "补丁不存在", 404)
    if patch.status in ("accepted", "rejected"):
        raise DomainError("patch_resolved", "补丁已处理完毕", 409)

    stmt = select(PatchItem).where(
        PatchItem.patch_id == patch_id,
        PatchItem.status.in_(["pending", "failed"]),
    )
    if item_ids:
        stmt = stmt.where(PatchItem.id.in_(item_ids))
    items = list(db.scalars(stmt).all())
    if not items:
        raise DomainError("no_items", "没有可采纳的条目", 409)

    savepoint = db.begin_nested()
    current_item_id: str | None = None
    try:
        for item in items:
            current_item_id = item.id
            _apply(db, patch, item)
            db.flush()
            current_item_id = None
    except (DomainError, IntegrityError) as exc:
        savepoint.rollback()
        if isinstance(exc, DomainError):
            code, message = exc.code, exc.message
            failed_id = exc.item_id or current_item_id
        else:
            code, message = "database_error", "数据库约束冲突"
            failed_id = current_item_id
        for item in items:
            item.status = "failed"
            if item.id == failed_id:
                item.error = f"{code}: {message}"
            else:
                item.error = f"batch_aborted: {message}"
        _refresh_status(db, patch)
        db.commit()
        errors = [
            {
                "item_id": item.id,
                "code": (item.error or "").split(":", 1)[0],
                "message": item.error or "",
            }
            for item in items
        ]
        raise DomainError(
            "patch_failed",
            "本批变更未写入，所选条目已标记失败",
            409,
            {"patch_id": patch.id, "errors": errors},
        ) from exc

    savepoint.commit()
    for item in items:
        item.status = "accepted"
        item.error = None
    _refresh_status(db, patch)
    db.commit()
    db.refresh(patch)
    return patch


def reject_patch(db: Session, patch_id: str, item_ids: list[str]) -> ProposedPatch:
    patch = db.get(ProposedPatch, patch_id)
    if patch is None:
        raise DomainError("patch_not_found", "补丁不存在", 404)
    if patch.status in ("accepted", "rejected"):
        raise DomainError("patch_resolved", "补丁已处理完毕", 409)

    stmt = select(PatchItem).where(
        PatchItem.patch_id == patch_id,
        PatchItem.status.in_(["pending", "failed"]),
    )
    if item_ids:
        stmt = stmt.where(PatchItem.id.in_(item_ids))
    items = list(db.scalars(stmt).all())
    if not items:
        raise DomainError("no_items", "没有可拒绝的条目", 409)

    for item in items:
        item.status = "rejected"
        item.error = None
    _refresh_status(db, patch)
    db.commit()
    db.refresh(patch)
    return patch
