import json

from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from app.errors import DomainError
from app.models import Entity, Event, GraphLayout, OutlineNode, Relation
from app.schemas.graph import (
    GraphEdge,
    GraphMeta,
    GraphNode,
    GraphOut,
    LayoutItem,
    LayoutOut,
)

NODE_LIMIT = 300


def _layouts(db: Session, project_id: str, view: str) -> dict[str, GraphLayout]:
    rows = db.scalars(
        select(GraphLayout).where(
            GraphLayout.project_id == project_id, GraphLayout.view == view
        )
    ).all()
    return {row.node_id: row for row in rows}


def _apply_layout(nodes: list[GraphNode], layouts: dict[str, GraphLayout]) -> None:
    for node in nodes:
        row = layouts.get(node.id)
        if row is not None:
            node.x = row.x
            node.y = row.y


def _finish(
    view: str,
    nodes: list[GraphNode],
    edges: list[GraphEdge],
    layouts: dict[str, GraphLayout],
) -> GraphOut:
    _apply_layout(nodes, layouts)
    return GraphOut(
        view=view,
        nodes=nodes,
        edges=edges,
        meta=GraphMeta(
            node_count=len(nodes),
            edge_count=len(edges),
            over_limit=len(nodes) > NODE_LIMIT,
            layout_saved=bool(layouts),
        ),
    )


def _outline_subtree_ids(db: Session, project_id: str, volume_id: str) -> set[str]:
    nodes = db.scalars(
        select(OutlineNode).where(OutlineNode.project_id == project_id)
    ).all()
    by_id = {node.id: node for node in nodes}
    children: dict[str | None, list[OutlineNode]] = {}
    for node in nodes:
        children.setdefault(node.parent_id, []).append(node)
    if volume_id not in by_id:
        raise DomainError("invalid_volume", "卷节点不存在或不属于本项目", 422)
    result: set[str] = set()
    stack = [by_id[volume_id]]
    while stack:
        current = stack.pop()
        if current.id in result:
            continue
        result.add(current.id)
        stack.extend(children.get(current.id, []))
    return result


def _timeline(
    db: Session,
    project_id: str,
    sort: str,
    character_id: str | None,
    location_id: str | None,
    volume_id: str | None,
    min_importance: int,
) -> GraphOut:
    events = list(
        db.scalars(
            select(Event)
            .options(selectinload(Event.participants))
            .where(Event.project_id == project_id)
        ).all()
    )
    if character_id:
        events = [
            event
            for event in events
            if any(participant.entity_id == character_id for participant in event.participants)
        ]
    if location_id:
        events = [event for event in events if event.location_id == location_id]
    if volume_id:
        subtree = _outline_subtree_ids(db, project_id, volume_id)
        events = [event for event in events if event.outline_node_id in subtree]
    if min_importance > 0:
        events = [event for event in events if event.importance >= min_importance]

    entities = db.scalars(select(Entity).where(Entity.project_id == project_id)).all()
    names = {entity.id: entity.name for entity in entities}

    known: list[Event] = []
    unknown: list[Event] = []
    for event in events:
        if event.time_precision == "unknown" or event.time_sort_start is None:
            unknown.append(event)
        else:
            known.append(event)

    if sort == "narrative":
        known.sort(key=lambda event: (event.narrative_order, event.title))
    else:
        known.sort(key=lambda event: (event.time_sort_start or 0.0, event.title))
    unknown.sort(key=lambda event: (event.narrative_order, event.title))

    nodes: list[GraphNode] = []
    known_index = 0
    unknown_index = 0
    unknown_ids = {event.id for event in unknown}
    for event in known + unknown:
        is_unknown = event.id in unknown_ids
        if is_unknown:
            x = 80 + unknown_index * 260
            y = 320
            unknown_index += 1
        else:
            x = 80 + known_index * 260
            y = 120
            known_index += 1
        nodes.append(
            GraphNode(
                id=event.id,
                kind="event",
                label=event.title,
                x=float(x),
                y=float(y),
                data={
                    "time_label": event.time_label,
                    "time_precision": event.time_precision,
                    "importance": event.importance,
                    "location": names.get(event.location_id or "", ""),
                    "participants": [
                        names.get(participant.entity_id, participant.entity_id)
                        for participant in event.participants
                    ],
                    "summary": event.summary,
                },
            )
        )

    edges = [
        GraphEdge(
            id=f"seq-{index}",
            source=known[index].id,
            target=known[index + 1].id,
            type="sequence",
            label="",
            strength=1,
            data={},
        )
        for index in range(len(known) - 1)
    ]
    return _finish("timeline", nodes, edges, _layouts(db, project_id, "timeline"))


def _world(
    db: Session,
    project_id: str,
    entity_type: str | None,
    relation_type: str | None,
    status: str | None,
) -> GraphOut:
    entities = [
        entity
        for entity in db.scalars(
            select(Entity).where(Entity.project_id == project_id)
        ).all()
        if entity.type != "location"
    ]
    if entity_type:
        entities = [entity for entity in entities if entity.type == entity_type]
    if status:
        entities = [entity for entity in entities if entity.status == status]

    ids = {entity.id for entity in entities}
    relations = []
    if ids:
        stmt = select(Relation).where(
            Relation.project_id == project_id,
            Relation.source_id.in_(ids),
            Relation.target_id.in_(ids),
        )
        if relation_type:
            stmt = stmt.where(Relation.type == relation_type)
        relations = list(db.scalars(stmt).all())

    nodes = [
        GraphNode(
            id=entity.id,
            kind="entity",
            label=entity.name,
            x=float(80 + (index % 4) * 260),
            y=float(80 + (index // 4) * 180),
            data={
                "entity_type": entity.type,
                "status": entity.status,
                "summary": entity.summary,
            },
        )
        for index, entity in enumerate(entities)
    ]
    edges = [
        GraphEdge(
            id=relation.id,
            source=relation.source_id,
            target=relation.target_id,
            type=relation.type,
            label=relation.label or relation.type,
            directed=relation.directed,
            strength=relation.strength,
            data=relation.attributes_json,
        )
        for relation in relations
    ]
    return _finish("world", nodes, edges, _layouts(db, project_id, "world"))


def _map(
    db: Session,
    project_id: str,
    status: str | None,
) -> GraphOut:
    entities = [
        entity
        for entity in db.scalars(
            select(Entity).where(Entity.project_id == project_id)
        ).all()
        if entity.type == "location"
    ]
    if status:
        entities = [entity for entity in entities if entity.status == status]

    ids = {entity.id for entity in entities}
    relations = (
        list(
            db.scalars(
                select(Relation).where(
                    Relation.project_id == project_id,
                    Relation.type == "route",
                    Relation.source_id.in_(ids),
                    Relation.target_id.in_(ids),
                )
            ).all()
        )
        if ids
        else []
    )

    event_counts = {
        location_id: count
        for location_id, count in db.execute(
            select(Event.location_id, func.count(Event.id))
            .where(Event.project_id == project_id, Event.location_id.is_not(None))
            .group_by(Event.location_id)
        ).all()
    }

    grouped: dict[str, list[Entity]] = {}
    for entity in entities:
        region = str(entity.attributes_json.get("region") or "未归属区域")
        grouped.setdefault(region, []).append(entity)

    nodes: list[GraphNode] = []
    for region_index, (region, group) in enumerate(grouped.items()):
        for index, entity in enumerate(group):
            nodes.append(
                GraphNode(
                    id=entity.id,
                    kind="entity",
                    label=entity.name,
                    x=float(80 + (index % 3) * 260),
                    y=float(80 + region_index * 240),
                    data={
                        "region": region,
                        "event_count": event_counts.get(entity.id, 0),
                        "controlling_faction": entity.attributes_json.get(
                            "controlling_faction", ""
                        ),
                        "summary": entity.summary,
                        "attributes": json.loads(json.dumps(entity.attributes_json)),
                    },
                )
            )

    edges = [
        GraphEdge(
            id=relation.id,
            source=relation.source_id,
            target=relation.target_id,
            type="route",
            label=relation.label or "路线",
            directed=relation.directed,
            strength=relation.strength,
            data=relation.attributes_json,
        )
        for relation in relations
    ]
    return _finish("map", nodes, edges, _layouts(db, project_id, "map"))


def build_graph(
    db: Session,
    project_id: str,
    view: str,
    sort: str = "story",
    entity_type: str | None = None,
    relation_type: str | None = None,
    status: str | None = None,
    character_id: str | None = None,
    location_id: str | None = None,
    volume_id: str | None = None,
    min_importance: int = 0,
) -> GraphOut:
    if view == "timeline":
        return _timeline(
            db, project_id, sort, character_id, location_id, volume_id, min_importance
        )
    if view == "world":
        return _world(db, project_id, entity_type, relation_type, status)
    return _map(db, project_id, status)


def save_layout(
    db: Session, project_id: str, view: str, items: list[LayoutItem]
) -> LayoutOut:
    for item in items:
        row = db.get(GraphLayout, (project_id, view, item.node_id))
        if row is None:
            db.add(
                GraphLayout(
                    project_id=project_id,
                    view=view,
                    node_id=item.node_id,
                    x=item.x,
                    y=item.y,
                )
            )
        else:
            row.x = item.x
            row.y = item.y
    db.commit()
    return LayoutOut(saved=len(items))
