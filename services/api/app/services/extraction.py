from typing import Any

from pydantic import ValidationError
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.errors import DomainError
from app.models import Entity, Project, Relation, new_id
from app.schemas.extraction import BibleExtraction, ExtractedEntity, ExtractedRelation
from app.services.validation import normalize_attributes
from app.writing.llm import WritingLLM, WritingLLMError

MAX_ENTITIES = 60
MAX_RELATIONS = 100

EXTRACTION_SYSTEM_PROMPT = (
    "你是中文长篇小说设定整理助手。用户会提供一段人类撰写的文字（可能是故事正文、大纲、设定说明或简介）。"
    "请从中提取结构化的小说圣经，只依据文本中明确出现或可以直接推断的信息，不要凭空编造。\n"
    "只输出一个 JSON 对象，不要输出 Markdown 代码块或额外解释。字段为：\n"
    '{"title": string, "genre": string, "theme": string, "tone": string, "pov": string, '
    '"synopsis": string, "entities": [...], "relations": [...]}。\n'
    "title：文本中有明确书名/篇名则使用；否则根据内容拟一个不超过 20 字的书名。\n"
    "synopsis：用 1-3 句话概括简介，不超过 200 字。\n"
    "genre：题材（如玄幻、悬疑、历史、都市、科幻）；theme：主题；tone：整体基调；"
    "pov：叙事视角（如第一人称、第三人称限知）。无法判断时均为空字符串。\n"
    "entities：人物、地点、势力、物品、规则、概念。type 只能是 "
    "character|location|faction|item|rule|concept。name 使用文本中的规范名称（不要用别称），"
    "aliases 列出别称，summary 用 1-2 句话概括，attributes 只填与类型相关的字段：\n"
    "character: gender, age, appearance, personality, goal, fear, arc, current_state；\n"
    "location: region, terrain, climate, population, controlling_faction, coordinates；\n"
    "faction: goal, ideology, leader, size, allies；\n"
    "item: item_type, abilities, cost, owner；\n"
    "rule: content, scope, exceptions, cost；\n"
    "concept: history, legend, taboo, disputed_versions。\n"
    "attributes 的值统一用字符串，没有信息的字段不要填。\n"
    "relations：实体之间的关系，source 与 target 必须是 entities 中的 name；"
    "type 用简短英文标识（如 ally、enemy、family、mentor、belongs_to、located_in、route 等）；"
    "label 为中文关系说明；directed 表示是否有方向；strength 为 1-5 的整数。"
    "没有关系时 relations 为空数组。"
)


def _strip_code_fence(raw: str) -> str:
    text = raw.strip()
    if not text.startswith("```"):
        return text
    lines = text.splitlines()[1:]
    if lines and lines[-1].strip() == "```":
        lines = lines[:-1]
    return "\n".join(lines).strip()


def _coerce_attributes(raw: dict[str, Any]) -> dict[str, str]:
    result: dict[str, str] = {}
    for key, value in raw.items():
        if isinstance(value, str):
            result[str(key)] = value
        elif isinstance(value, bool):
            result[str(key)] = "是" if value else "否"
        elif isinstance(value, (int, float)):
            result[str(key)] = str(value)
        elif isinstance(value, list):
            parts = [str(item) for item in value if isinstance(item, (str, int, float))]
            if parts:
                result[str(key)] = "、".join(parts)
    return result


def sanitize_extraction(extraction: BibleExtraction) -> BibleExtraction:
    entities: list[ExtractedEntity] = []
    seen: set[tuple[str, str]] = set()
    for item in extraction.entities:
        name = item.name.strip()
        if not name or (item.type, name) in seen:
            continue
        seen.add((item.type, name))
        aliases: list[str] = []
        for alias in item.aliases:
            alias = alias.strip()
            if alias and alias != name and alias not in aliases:
                aliases.append(alias)
        entities.append(
            ExtractedEntity(
                type=item.type,
                name=name,
                aliases=aliases,
                summary=item.summary.strip(),
                attributes=_coerce_attributes(item.attributes),
            )
        )
        if len(entities) >= MAX_ENTITIES:
            break

    lookup: dict[str, str] = {}
    for item in entities:
        lookup.setdefault(item.name, item.name)
        for alias in item.aliases:
            lookup.setdefault(alias, item.name)

    relations: list[ExtractedRelation] = []
    seen_relations: set[tuple[str, str, str]] = set()
    for item in extraction.relations:
        source = lookup.get(item.source.strip())
        target = lookup.get(item.target.strip())
        if source is None or target is None or source == target:
            continue
        relation_type = item.type.strip()[:40] or "related"
        key = (source, target, relation_type)
        if key in seen_relations:
            continue
        seen_relations.add(key)
        relations.append(
            ExtractedRelation(
                source=source,
                target=target,
                type=relation_type,
                label=item.label.strip()[:120],
                description=item.description.strip(),
                directed=item.directed,
                strength=item.strength,
            )
        )
        if len(relations) >= MAX_RELATIONS:
            break

    return BibleExtraction(
        title=extraction.title.strip()[:200] or "未命名作品",
        genre=extraction.genre.strip()[:80],
        theme=extraction.theme.strip(),
        tone=extraction.tone.strip(),
        pov=extraction.pov.strip(),
        synopsis=extraction.synopsis.strip(),
        entities=entities,
        relations=relations,
    )


def parse_extraction(raw: str) -> BibleExtraction:
    text = _strip_code_fence(raw)
    try:
        extraction = BibleExtraction.model_validate_json(text)
    except ValidationError as exc:
        raise DomainError("invalid_llm_output", "模型返回内容无法解析，请重试", 502) from exc
    return sanitize_extraction(extraction)


async def extract_bible(llm: WritingLLM, text: str) -> BibleExtraction:
    messages = [{"role": "user", "content": f"请从以下文字中提取小说圣经：\n\n{text}"}]
    try:
        raw = await llm.generate_json(
            system=EXTRACTION_SYSTEM_PROMPT, messages=messages, context=""
        )
    except WritingLLMError as exc:
        status_code = 503 if exc.code == "llm_not_configured" else 502
        raise DomainError(exc.code, exc.message, status_code) from exc
    try:
        return parse_extraction(raw)
    except DomainError as exc:
        messages.append({"role": "assistant", "content": raw})
        messages.append(
            {
                "role": "user",
                "content": f"上一次输出不合法：{exc.message}。请只输出符合约定 JSON schema 的对象。",
            }
        )
        try:
            retry_raw = await llm.generate_json(
                system=EXTRACTION_SYSTEM_PROMPT, messages=messages, context=""
            )
        except WritingLLMError as retry_exc:
            status_code = 503 if retry_exc.code == "llm_not_configured" else 502
            raise DomainError(retry_exc.code, retry_exc.message, status_code) from retry_exc
        return parse_extraction(retry_raw)


def create_project_from_extraction(db: Session, extraction: BibleExtraction) -> Project:
    data = sanitize_extraction(extraction)
    project = Project(
        title=data.title,
        genre=data.genre,
        theme=data.theme,
        tone=data.tone,
        pov=data.pov,
        synopsis=data.synopsis,
    )
    db.add(project)
    try:
        db.flush()
        entity_ids: dict[str, str] = {}
        for item in data.entities:
            entity_id = new_id()
            db.add(
                Entity(
                    id=entity_id,
                    project_id=project.id,
                    type=item.type,
                    name=item.name,
                    aliases_json=item.aliases,
                    summary=item.summary,
                    attributes_json=normalize_attributes(item.type, item.attributes),
                    status="draft",
                )
            )
            entity_ids.setdefault(item.name, entity_id)
            for alias in item.aliases:
                entity_ids.setdefault(alias, entity_id)
        for item in data.relations:
            source_id = entity_ids.get(item.source)
            target_id = entity_ids.get(item.target)
            if source_id is None or target_id is None or source_id == target_id:
                continue
            db.add(
                Relation(
                    project_id=project.id,
                    source_id=source_id,
                    target_id=target_id,
                    type=item.type,
                    label=item.label,
                    description=item.description,
                    attributes_json={},
                    directed=item.directed,
                    strength=item.strength,
                    status="draft",
                )
            )
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise DomainError("extraction_commit_failed", "创建项目失败，请重试", 409) from exc
    except DomainError:
        db.rollback()
        raise
    db.refresh(project)
    return project
