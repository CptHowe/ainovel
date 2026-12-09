from collections import defaultdict

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.errors import DomainError
from app.models import Chapter, ChapterVersion, Entity, GenerationRun, OutlineNode, Scene
from app.schemas.chapter import PlanIn


def get_chapter_or_404(db: Session, chapter_id: str) -> Chapter:
    chapter = db.get(Chapter, chapter_id)
    if chapter is None:
        raise DomainError("chapter_not_found", "章节不存在", 404)
    return chapter


def ordered_outline_nodes(db: Session, project_id: str) -> list[OutlineNode]:
    nodes = db.scalars(select(OutlineNode).where(OutlineNode.project_id == project_id)).all()
    children: dict[str | None, list[OutlineNode]] = defaultdict(list)
    for node in nodes:
        children[node.parent_id].append(node)
    for group in children.values():
        group.sort(key=lambda item: (item.order_index, item.title))

    ordered: list[OutlineNode] = []

    def walk(parent_id: str | None) -> None:
        for node in children.get(parent_id, []):
            ordered.append(node)
            walk(node.id)

    walk(None)
    return ordered


def create_chapter(
    db: Session, project_id: str, outline_node_id: str, target_words: int | None
) -> Chapter:
    node = db.get(OutlineNode, outline_node_id)
    if node is None or node.project_id != project_id:
        raise DomainError("outline_node_not_found", "大纲节点不存在", 404)
    if node.kind != "chapter":
        raise DomainError("outline_node_not_chapter", "只能从 chapter 节点创建章节", 422)
    existing = db.scalar(select(Chapter.id).where(Chapter.outline_node_id == node.id))
    if existing:
        raise DomainError("chapter_exists", "该大纲节点已创建章节", 409, {"chapter_id": existing})
    chapter = Chapter(
        project_id=project_id,
        outline_node_id=node.id,
        title=node.title,
        target_words=target_words,
        style_guide_json={},
    )
    db.add(chapter)
    db.commit()
    db.refresh(chapter)
    return chapter


def list_chapters(db: Session, project_id: str) -> list[Chapter]:
    chapters = db.scalars(select(Chapter).where(Chapter.project_id == project_id)).all()
    by_outline = {chapter.outline_node_id: chapter for chapter in chapters}
    return [
        by_outline[node.id]
        for node in ordered_outline_nodes(db, project_id)
        if node.kind == "chapter" and node.id in by_outline
    ]


def _validate_scene_entities(db: Session, project_id: str, plan: PlanIn) -> None:
    for index, scene in enumerate(plan.scenes):
        if scene.pov_entity_id:
            entity = db.get(Entity, scene.pov_entity_id)
            if entity is None or entity.project_id != project_id or entity.type != "character":
                raise DomainError(
                    "invalid_scene_entity",
                    f"第 {index + 1} 个场景的 POV 实体无效",
                    422,
                    {"field": "pov_entity_id"},
                )
        if scene.location_id:
            entity = db.get(Entity, scene.location_id)
            if entity is None or entity.project_id != project_id or entity.type != "location":
                raise DomainError(
                    "invalid_scene_entity",
                    f"第 {index + 1} 个场景的地点实体无效",
                    422,
                    {"field": "location_id"},
                )


def replace_scenes(db: Session, chapter: Chapter, plan: PlanIn) -> list[Scene]:
    _validate_scene_entities(db, chapter.project_id, plan)
    db.query(Scene).filter(Scene.chapter_id == chapter.id).delete()
    scenes = [
        Scene(
            chapter_id=chapter.id,
            order_index=float(index + 1),
            title=item.title,
            goal=item.goal,
            conflict=item.conflict,
            turn=item.turn,
            pov_entity_id=item.pov_entity_id,
            pov_name=item.pov_name,
            location_id=item.location_id,
            location_name=item.location_name,
            beats_json=item.beats,
            estimated_words=item.estimated_words,
        )
        for index, item in enumerate(plan.scenes)
    ]
    db.add_all(scenes)
    chapter.status = "drafting"
    db.commit()
    for scene in scenes:
        db.refresh(scene)
    return scenes


def delete_chapter(db: Session, chapter: Chapter) -> None:
    active = db.scalar(
        select(GenerationRun.id).where(
            GenerationRun.chapter_id == chapter.id,
            GenerationRun.status.in_(("queued", "running")),
        )
    )
    if active:
        raise DomainError("run_in_progress", "章节正在生成", 409, {"run_id": active})
    db.delete(chapter)
    db.commit()


def next_version_number(db: Session, chapter_id: str) -> int:
    current = db.scalar(
        select(func.max(ChapterVersion.version)).where(ChapterVersion.chapter_id == chapter_id)
    )
    return int(current or 0) + 1
