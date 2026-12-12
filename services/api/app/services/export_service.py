import json
import re
import time
from datetime import datetime
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import get_settings
from app.errors import DomainError
from app.models import Chapter, ChapterVersion, Project
from app.schemas.bible import BibleOut
from app.schemas.export import ExportOut
from app.services.bible import get_bible
from app.services.chapter_service import ordered_outline_nodes

TYPE_HEADINGS = {
    "character": "人物",
    "location": "地点",
    "faction": "势力",
    "item": "物品",
    "rule": "规则",
    "concept": "概念",
}


def _sanitize_title(title: str) -> str:
    cleaned = re.sub(r"[^\w\u4e00-\u9fff-]+", "_", title).strip("_")
    return cleaned[:60] or "project"


def _render_markdown(bible: BibleOut) -> str:
    project = bible.project
    lines = [
        f"# {project.title}",
        "",
        f"- 题材：{project.genre or '未设定'}",
        f"- 目标字数：{project.target_words or '未设定'}",
        f"- 主题：{project.theme or '未设定'}",
        f"- 基调：{project.tone or '未设定'}",
        f"- 视角：{project.pov or '未设定'}",
        f"- 简介：{project.synopsis or '未设定'}",
        "",
        "## 实体设定",
        "",
    ]
    for entity_type, heading in TYPE_HEADINGS.items():
        group = [entity for entity in bible.entities if entity.type == entity_type]
        if not group:
            continue
        lines.append(f"### {heading}")
        lines.append("")
        for entity in group:
            aliases = f"（别名：{'、'.join(entity.aliases_json)}）" if entity.aliases_json else ""
            lines.append(f"- **{entity.name}**{aliases}：{entity.summary or '无简介'}")
            if entity.attributes_json:
                lines.append(
                    f"  - 属性：`{json.dumps(entity.attributes_json, ensure_ascii=False)}`"
                )
        lines.append("")

    names = {entity.id: entity.name for entity in bible.entities}
    lines.extend(["## 关系表", "", "| 源 | 关系 | 目标 | 强度 |", "|---|---|---|---|"])
    for relation in bible.relations:
        lines.append(
            f"| {names.get(relation.source_id, relation.source_id)} "
            f"| {relation.type} | {names.get(relation.target_id, relation.target_id)} "
            f"| {relation.strength} |"
        )
    lines.append("")

    lines.extend(["## 事件时间线", ""])
    for event in bible.events:
        location = names.get(event.location_id or "", "")
        participants = "、".join(
            names.get(participant.entity_id, participant.entity_id)
            for participant in event.participants
        )
        suffix = "".join(
            part
            for part in [
                f" @ {location}" if location else "",
                f"（{participants}）" if participants else "",
            ]
            if part
        )
        lines.append(
            f"- {event.time_label or '未知时间'}：{event.title}{suffix} — {event.summary}"
        )
    lines.append("")

    lines.extend(["## 大纲", ""])
    depth = {node.id: 0 for node in bible.outline}
    for node in bible.outline:
        if node.parent_id and node.parent_id in depth:
            depth[node.id] = depth[node.parent_id] + 1
    for node in bible.outline:
        indent = "  " * depth[node.id]
        lines.append(f"{indent}- [{node.status}] {node.title}（{node.kind}）")
    lines.append("")
    return "\n".join(lines)


def _approved_chapters(db: Session, project_id: str) -> list[tuple[Chapter, ChapterVersion]]:
    chapters = {
        item.outline_node_id: item
        for item in db.scalars(select(Chapter).where(Chapter.project_id == project_id)).all()
    }
    result: list[tuple[Chapter, ChapterVersion]] = []
    for node in ordered_outline_nodes(db, project_id):
        if node.kind != "chapter":
            continue
        chapter = chapters.get(node.id)
        if chapter is None or chapter.status != "approved" or not chapter.approved_version_id:
            continue
        version = db.get(ChapterVersion, chapter.approved_version_id)
        if version:
            result.append((chapter, version))
    return result


def cleanup_exports(directory: Path, keep_count: int, retention_days: int) -> list[Path]:
    files: list[Path] = []
    if directory.exists():
        files = [
            path
            for path in directory.iterdir()
            if path.is_file() and path.suffix in {".md", ".json"}
        ]
    files.sort(key=lambda path: path.stat().st_mtime, reverse=True)
    now = time.time()
    removed: list[Path] = []
    for index, path in enumerate(files):
        too_many = keep_count > 0 and index >= keep_count
        too_old = (
            retention_days > 0
            and now - path.stat().st_mtime > retention_days * 86400
        )
        if too_many or too_old:
            path.unlink(missing_ok=True)
            removed.append(path)
    return removed


def export_project(db: Session, project: Project, export_format: str) -> ExportOut:
    bible = get_bible(db, project)
    chapters = _approved_chapters(db, project.id)
    if export_format == "json":
        payload = bible.model_dump(mode="json")
        payload["chapters"] = [
            {
                "id": chapter.id,
                "title": chapter.title,
                "order": index + 1,
                "word_count": version.word_count,
                "content": version.content,
                "summary": chapter.summary,
            }
            for index, (chapter, version) in enumerate(chapters)
        ]
        text = json.dumps(payload, ensure_ascii=False, indent=2)
        extension = "json"
    else:
        text = _render_markdown(bible)
        if chapters:
            text += "\n## 正文\n\n"
            for index, (chapter, version) in enumerate(chapters, start=1):
                text += f"### 第 {index} 章 {chapter.title}\n\n{version.content}\n\n"
        extension = "md"

    exports_dir = Path(get_settings().exports_dir)
    exports_dir.mkdir(parents=True, exist_ok=True)
    timestamp = datetime.now().strftime("%Y%m%d-%H%M%S-%f")
    path = exports_dir / f"{_sanitize_title(project.title)}-{timestamp}.{extension}"
    resolved = path.resolve()
    if resolved.parent != exports_dir.resolve():
        raise DomainError("invalid_export_path", "导出路径非法", 400)
    data = text.encode("utf-8")
    resolved.write_bytes(data)
    settings = get_settings()
    cleanup_exports(
        exports_dir,
        settings.export_keep_count,
        settings.export_retention_days,
    )
    return ExportOut(format=export_format, path=str(resolved), bytes=len(data))
