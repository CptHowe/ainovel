from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Chapter, ChapterVersion, Entity, Event, EventEntity, Project, Relation
from app.services.chapter_service import ordered_outline_nodes
from app.writing.schemas import StyleGuide


class ContextPack:
    def __init__(self, text: str, sections: dict[str, int], truncated: list[str]) -> None:
        self.text = text
        self.sections = sections
        self.truncated = truncated


def _clip(text: str, limit: int) -> str:
    return text if len(text) <= limit else text[:limit].rstrip() + "……"


def _previous_approved(db: Session, project_id: str, chapter: Chapter) -> Chapter | None:
    ordered = ordered_outline_nodes(db, project_id)
    chapters = {
        item.outline_node_id: item
        for item in db.scalars(select(Chapter).where(Chapter.project_id == project_id)).all()
    }
    found_current = False
    previous: Chapter | None = None
    for node in ordered:
        if node.kind != "chapter":
            continue
        candidate = chapters.get(node.id)
        if candidate and candidate.id == chapter.id:
            found_current = True
            break
        if candidate and candidate.status == "approved" and candidate.approved_version_id:
            previous = candidate
    return previous if found_current else None


def _style_text(guide: StyleGuide | None) -> str:
    if guide is None:
        return ""
    lines: list[str] = []
    if guide.name:
        lines.append(f"风格：{guide.name}")
    if guide.summary:
        lines.append(f"摘要：{guide.summary}")
    if guide.narrative_rules:
        lines.append("规则：")
        lines.extend(f"- {rule}" for rule in guide.narrative_rules[:12])
    if guide.style_examples:
        lines.append("风格示例（只参考节奏与句式，禁止照抄专名与整句）：")
        lines.extend(f"- {item[:200]}" for item in guide.style_examples[:3])
    if guide.lexicon:
        lines.append("常用词：" + "、".join(guide.lexicon[:20]))
    if guide.anti_patterns:
        lines.append("避免：")
        lines.extend(f"- {rule}" for rule in guide.anti_patterns[:12])
    return "\n".join(lines)


def build_context(
    db: Session,
    project: Project,
    chapter: Chapter,
    scenes: list,
    instructions: str,
    budget: int,
    guide: StyleGuide | None = None,
) -> ContextPack:
    scenes = scenes or []
    previous = _previous_approved(db, project.id, chapter)
    previous_tail = ""
    previous_summary = ""
    if previous and previous.approved_version_id:
        version = db.get(ChapterVersion, previous.approved_version_id)
        if version:
            previous_tail = version.content[-1200:]
            previous_summary = previous.summary

    query = " ".join(
        [chapter.title, chapter.summary, previous_summary, previous_tail]
        + [
            f"{scene.title} {scene.goal} {scene.conflict} {scene.turn} {' '.join(scene.beats_json)}"
            for scene in scenes
        ]
    )
    entities = db.scalars(select(Entity).where(Entity.project_id == project.id)).all()
    matched = [
        entity
        for entity in entities
        if entity.name in query or any(alias in query for alias in entity.aliases_json)
    ]
    forced_ids = {scene.pov_entity_id for scene in scenes if scene.pov_entity_id}
    forced_ids |= {scene.location_id for scene in scenes if scene.location_id}
    matched = [entity for entity in entities if entity.id in forced_ids or entity in matched][:12]
    matched_ids = {entity.id for entity in matched}
    entity_by_id = {entity.id: entity for entity in entities}

    relations = db.scalars(
        select(Relation).where(
            Relation.project_id == project.id,
            (Relation.source_id.in_(matched_ids)) | (Relation.target_id.in_(matched_ids)),
        )
    ).all()[:20]
    neighbor_ids: set[str] = set()
    for relation in relations:
        neighbor_ids.add(relation.source_id)
        neighbor_ids.add(relation.target_id)
    neighbors = [
        entity_by_id[entity_id]
        for entity_id in neighbor_ids
        if entity_id not in matched_ids and entity_id in entity_by_id
    ][:8]
    events = db.scalars(
        select(Event)
        .where(
            Event.project_id == project.id,
            (Event.outline_node_id == chapter.outline_node_id)
            | Event.id.in_(
                select(EventEntity.event_id).where(EventEntity.entity_id.in_(matched_ids))
            ),
        )
        .order_by(Event.narrative_order)
    ).all()[:10]

    project_text = (
        f"书名：{project.title}\n题材：{project.genre}\n基调：{project.tone}\n"
        f"视角：{project.pov}\n主题：{project.theme}\n简介：{project.synopsis}"
    )
    outline_text = f"本章大纲：{chapter.title}\n{chapter.summary}"
    entity_lines = []
    for entity in [*matched, *neighbors]:
        attributes = "；".join(f"{key}={value}" for key, value in entity.attributes_json.items())
        entity_lines.append(
            f"- [{entity.type}/{entity.status}] {entity.name}：{entity.summary}；{attributes}"
        )
    names = {entity.id: entity.name for entity in entities}
    relation_text = "\n".join(
        f"- {names.get(relation.source_id, relation.source_id)} "
        f"-{relation.type}-> {names.get(relation.target_id, relation.target_id)}"
        for relation in relations
    )
    event_text = "\n".join(
        f"- {event.time_label or '未知时间'}：{event.title} - {event.summary}" for event in events
    )
    memory_text = f"前章摘要：{previous_summary}\n上章结尾：{previous_tail}"

    sections = {
        "instructions": _clip(instructions, 1200),
        "outline": _clip(outline_text, 1500),
        "project": _clip(project_text, 1200),
        "style": _clip(_style_text(guide), 2400),
        "memory": _clip(memory_text, 2000),
        "entities": _clip("\n".join(entity_lines), 3000),
        "relations": _clip(relation_text, 1500),
        "events": _clip(event_text, 1500),
    }
    priorities = [
        "instructions",
        "outline",
        "project",
        "style",
        "memory",
        "entities",
        "relations",
        "events",
    ]
    used = 0
    kept: dict[str, str] = {}
    truncated: list[str] = []
    for key in priorities:
        value = sections[key]
        remaining = budget - used
        if remaining <= 0:
            truncated.append(key)
            continue
        if len(value) > remaining:
            kept[key] = value[:remaining]
            truncated.append(key)
            used = budget
        else:
            kept[key] = value
            used += len(value)

    labels = {
        "instructions": "作者指示",
        "project": "项目与风格",
        "outline": "本章大纲",
        "style": "风格约束",
        "entities": "相关设定",
        "relations": "相关关系",
        "events": "相关事件",
        "memory": "前情记忆",
    }
    lines = [f"## {labels[key]}\n{kept[key]}" for key in priorities if kept.get(key)]
    if truncated:
        lines.append(f"## 截断提示\n以下段落因预算被裁剪：{'、'.join(truncated)}")
    text = "\n\n".join(lines)
    return ContextPack(
        text=text,
        sections={key: len(value) for key, value in kept.items()},
        truncated=truncated,
    )
