import json
from typing import Protocol

from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.models import Entity, Event, OutlineNode, Project, Relation


class BibleRetriever(Protocol):
    def retrieve(
        self, db: Session, project: Project, query: str, budget: int = 6000
    ) -> str: ...


def _matches(entity: Entity, query: str) -> bool:
    if not query:
        return False
    if entity.name and entity.name in query:
        return True
    if any(alias and alias in query for alias in entity.aliases_json):
        return True
    if len(query) <= 30 and query in f"{entity.name}{entity.summary}":
        return True
    return False


class KeywordBibleRetriever:
    def retrieve(
        self, db: Session, project: Project, query: str, budget: int = 6000
    ) -> str:
        entities = list(
            db.scalars(select(Entity).where(Entity.project_id == project.id)).all()
        )
        counts: dict[str, int] = {}
        for entity in entities:
            counts[entity.type] = counts.get(entity.type, 0) + 1

        lines = [
            f"项目：{project.title}",
            f"题材：{project.genre or '未设定'}；目标字数：{project.target_words or '未设定'}",
            f"立意：{project.theme or '未设定'}；基调：{project.tone or '未设定'}；视角：{project.pov or '未设定'}",
            f"简介：{project.synopsis or '未设定'}",
            "实体统计："
            + "，".join(
                f"{name} {counts.get(name, 0)}"
                for name in ("character", "location", "faction", "item", "rule", "concept")
            ),
        ]

        characters = [entity for entity in entities if entity.type == "character"][:5]
        if characters:
            lines.append(
                "主要人物："
                + "；".join(f"{item.name}（{item.summary or '无简介'}）" for item in characters)
            )
        factions = [entity for entity in entities if entity.type == "faction"][:3]
        if factions:
            lines.append(
                "核心势力："
                + "；".join(f"{item.name}（{item.summary or '无简介'}）" for item in factions)
            )

        outline = list(
            db.scalars(
                select(OutlineNode)
                .where(OutlineNode.project_id == project.id)
                .order_by(OutlineNode.parent_id, OutlineNode.order_index)
                .limit(20)
            ).all()
        )
        if outline:
            lines.append("大纲骨架：" + " / ".join(f"{node.kind}:{node.title}" for node in outline))

        events = list(
            db.scalars(
                select(Event)
                .where(Event.project_id == project.id)
                .order_by(Event.narrative_order)
                .limit(20)
            ).all()
        )
        if events:
            lines.append(
                "最近事件："
                + "；".join(
                    f"{event.title}（{event.time_label or '未知时间'}）" for event in events
                )
            )

        matched = [entity for entity in entities if _matches(entity, query)][:8]
        if matched:
            ids = [entity.id for entity in matched]
            relations = list(
                db.scalars(
                    select(Relation).where(
                        or_(Relation.source_id.in_(ids), Relation.target_id.in_(ids))
                    )
                ).all()
            )
            neighbor_ids = {
                relation.source_id if relation.target_id in ids else relation.target_id
                for relation in relations
            }
            neighbor_ids -= set(ids)
            by_id = {entity.id: entity for entity in entities}
            related = [by_id[entity_id] for entity_id in neighbor_ids if entity_id in by_id]
            lines.append("相关实体：")
            for entity in matched + related:
                lines.append(
                    f"- {entity.type}/{entity.name}: {entity.summary or '无简介'} "
                    f"属性={json.dumps(entity.attributes_json, ensure_ascii=False)}"
                )

        text = "\n".join(lines)
        return text[:budget]
