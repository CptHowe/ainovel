import hashlib
import re
import time
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import get_settings
from app.errors import DomainError
from app.models import Chapter, ChapterVersion, StyleAsset, StyleSource
from app.schemas.style import SourceCreate

_DEMO_PARAGRAPH = (
    "雪落在檐角，灯焰被门缝里的风压低。沈砚没有回头，只把刀横在膝上。"
    "来客在对面坐下，袖口沾着未化的雪粒，像刚从很远的地方赶来。"
    "两个人都没有说话，客栈里只剩下木炭轻轻炸开的声响。\n"
)
_WARM_PARAGRAPH = (
    "炉火把窗纸映得发红。阿婆把汤碗推到客人面前，说：“先喝一口，雪路长。”"
    "客人捧着碗，指尖慢慢暖起来。他抬眼看她，像是想说谢谢，最后只点了点头。"
    "屋外的风绕过屋檐，屋里只剩下汤匙碰碗的轻响。\n"
)
_ACTION_PARAGRAPH = (
    "刀锋擦着门框劈下，木屑炸开。沈砚侧身，左脚踏碎薄冰，右手已经扣住来客的手腕。"
    "来客沉肩，反拧，袖口里滑出一截短刃。两人同时后退半步，雪地被靴底碾出两道深痕。"
    "谁都没有说话。下一息，灯焰被刀风压弯，影子在墙上撞成一团。\n"
)

BUILTIN_EXAMPLES = {
    "demo-cold-prose": {
        "title": "内置示例：冷峻短句",
        "license_note": "原创示例，CC0，仅用于演示",
        "content": _DEMO_PARAGRAPH * 80,
    },
    "demo-warm-dialogue": {
        "title": "内置示例：温暖对白",
        "license_note": "原创示例，CC0，仅用于演示",
        "content": _WARM_PARAGRAPH * 80,
    },
    "demo-dense-action": {
        "title": "内置示例：密集动作",
        "license_note": "原创示例，CC0，仅用于演示",
        "content": _ACTION_PARAGRAPH * 80,
    },
}


def normalize_text(text: str) -> str:
    normalized = text.replace("\r\n", "\n").replace("\r", "\n")
    normalized = re.sub(r"\n{3,}", "\n\n", normalized)
    return normalized.strip()


def corpus_root() -> Path:
    root = Path(get_settings().corpus_dir)
    root.mkdir(parents=True, exist_ok=True)
    return root


def _project_chapter_text(db: Session, project_id: str, chapter_ids: list[str]) -> str:
    parts: list[str] = []
    for chapter_id in chapter_ids:
        chapter = db.get(Chapter, chapter_id)
        if chapter is None or chapter.project_id != project_id:
            raise DomainError("chapter_not_found", "章节不存在", 404, {"chapter_id": chapter_id})
        if chapter.status != "approved" or not chapter.approved_version_id:
            raise DomainError(
                "chapter_not_approved", "只能使用已定稿章节", 422, {"chapter_id": chapter_id}
            )
        version = db.get(ChapterVersion, chapter.approved_version_id)
        if version is None:
            raise DomainError(
                "chapter_version_missing", "章节定稿版本缺失", 409, {"chapter_id": chapter_id}
            )
        parts.append(version.content.strip())
    return "\n\n".join(parts)


def create_source(db: Session, project_id: str, payload: SourceCreate) -> StyleSource:
    if not payload.rights_confirmed:
        raise DomainError("rights_not_confirmed", "必须确认版权", 422)
    if payload.source_type in ("upload", "public_domain") and len(payload.license_note.strip()) < 5:
        raise DomainError("license_note_required", "请填写不少于 5 个字符的授权说明", 422)

    title = payload.title.strip()
    if payload.source_type == "builtin":
        example = BUILTIN_EXAMPLES.get(payload.example_id or "")
        if example is None:
            raise DomainError("builtin_example_not_found", "内置示例不存在", 404)
        title = example["title"]
        license_note = example["license_note"]
        content = example["content"]
    elif payload.source_type == "project_chapters":
        license_note = payload.license_note.strip()
        content = _project_chapter_text(db, project_id, payload.chapter_ids or [])
    else:
        license_note = payload.license_note.strip()
        content = payload.content or ""

    if not title:
        title = "未命名语料"
    normalized = normalize_text(content)
    char_count = len(re.sub(r"\s+", "", normalized))
    if char_count < 5000:
        raise DomainError("source_too_short", "语料至少需要 5000 字", 422)
    if len(normalized.encode("utf-8")) > 2 * 1024 * 1024:
        raise DomainError("source_too_large", "语料不能超过 2 MB", 422)

    checksum = hashlib.sha256(normalized.encode("utf-8")).hexdigest()
    existing = db.scalar(
        select(StyleSource.id).where(
            StyleSource.project_id == project_id, StyleSource.checksum == checksum
        )
    )
    if existing:
        raise DomainError(
            "source_duplicate", "该语料已导入", 409, {"source_id": existing}
        )

    source = StyleSource(
        project_id=project_id,
        title=title[:200],
        source_type=payload.source_type,
        license_note=license_note,
        checksum=checksum,
        char_count=char_count,
        status="imported",
    )
    db.add(source)
    db.flush()

    folder = corpus_root() / project_id
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / f"{source.id}.txt"
    temp = path.with_suffix(".txt.tmp")
    temp.write_text(normalized, encoding="utf-8")
    temp.replace(path)
    source.file_path = str(path)
    db.commit()
    db.refresh(source)
    return source


def read_source_text(source: StyleSource) -> str:
    path = Path(source.file_path)
    if not path.exists():
        raise DomainError("source_file_missing", "语料文件缺失，请重新导入", 409)
    return path.read_text(encoding="utf-8")


def delete_source(db: Session, source: StyleSource) -> None:
    assets = db.scalars(
        select(StyleAsset.id).where(StyleAsset.source_id == source.id)
    ).all()
    if assets:
        raise DomainError(
            "source_in_use", "语料仍被风格资产引用", 409, {"assets": list(assets)}
        )
    path = Path(source.file_path) if source.file_path else None
    db.delete(source)
    db.commit()
    if path and path.exists():
        path.unlink()


def cleanup_orphan_temp_files(max_age_seconds: int = 86400) -> None:
    root = corpus_root()
    now = time.time()
    for path in root.rglob("*.tmp"):
        try:
            if now - path.stat().st_mtime > max_age_seconds:
                path.unlink()
        except OSError:
            continue
