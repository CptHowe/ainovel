from __future__ import annotations

import json
import re
from dataclasses import dataclass

from pydantic import BaseModel, ValidationError

from app.schemas.style import StyleObservation, StyleProfile, StyleSnippet, StyleStats
from app.style.metrics import compute_stats
from app.style.prompts import ANONYMIZE_SYSTEM, OBSERVATION_SYSTEM, REDUCE_SYSTEM
from app.writing.llm import WritingLLM, WritingLLMError


@dataclass
class AnalysisResult:
    stats: StyleStats
    profile: StyleProfile
    snippets: list[StyleSnippet]
    confidence: str


def split_chunks(text: str, max_chunks: int = 12, target_size: int = 2500) -> list[str]:
    paragraphs = [part.strip() for part in re.split(r"\n{2,}", text) if part.strip()]
    chunks: list[str] = []
    current = ""
    for paragraph in paragraphs:
        if current and len(current) + len(paragraph) + 2 > target_size:
            chunks.append(current)
            current = paragraph
        else:
            current = f"{current}\n\n{paragraph}".strip()
    if current:
        chunks.append(current)
    if len(chunks) <= max_chunks:
        return chunks
    step = len(chunks) / max_chunks
    return [chunks[int(index * step)] for index in range(max_chunks)]


def _paragraphs(text: str) -> list[str]:
    return [part.strip() for part in re.split(r"\n{2,}|\n", text) if 80 <= len(part.strip()) <= 220]


def select_snippets(text: str, stats: StyleStats, count: int = 3) -> list[str]:
    paragraphs = _paragraphs(text)
    if not paragraphs:
        paragraphs = [part.strip() for part in re.split(r"\n+", text) if part.strip()]
    ranked = sorted(
        paragraphs,
        key=lambda part: abs(len(part) - stats.paragraph_mean),
    )
    return ranked[:count]


class AnonymizedSnippets(BaseModel):
    snippets: list[str]


async def _json_model(llm: WritingLLM, model: type[BaseModel], system: str, user: str, context: str):
    messages = [{"role": "user", "content": user}]
    last_error = ""
    for _ in range(3):
        raw = await llm.generate_json(system=system, messages=messages, context=context)
        try:
            return model.model_validate_json(raw)
        except ValidationError as exc:
            last_error = str(exc)
            messages.extend(
                [
                    {"role": "assistant", "content": raw},
                    {"role": "user", "content": f"输出不符合 schema：{last_error}。请只输出修正后的 JSON。"},
                ]
            )
    raise WritingLLMError("invalid_style_output", last_error or "结构化输出失败")


async def analyze_text(text: str, llm: WritingLLM, source_id: str = "") -> AnalysisResult:
    stats = compute_stats(text)
    chunks = split_chunks(text)
    observations: list[StyleObservation] = []
    for chunk in chunks:
        try:
            observations.append(
                await _json_model(
                    llm,
                    StyleObservation,
                    OBSERVATION_SYSTEM,
                    f"文本块：\n{chunk}",
                    "无",
                )
            )
        except WritingLLMError:
            continue
    if not observations:
        raise WritingLLMError("style_analysis_failed", "所有文本块分析失败")

    if len(observations) == 1:
        observation = observations[0]
        profile = StyleProfile(
            **observation.model_dump(),
            summary=f"{observation.narrative_distance}；{observation.diction}",
            confidence="low",
        )
        confidence = "low"
    else:
        payload = json.dumps([item.model_dump() for item in observations], ensure_ascii=False)
        profile = await _json_model(
            llm, StyleProfile, REDUCE_SYSTEM, f"观察列表：\n{payload}", "无"
        )
        successful = len(observations)
        confidence = "high" if successful >= 8 else "medium" if successful >= 3 else "low"
        profile.confidence = confidence

    candidates = select_snippets(text, stats, 3)
    anonymized = await _json_model(
        llm,
        AnonymizedSnippets,
        ANONYMIZE_SYSTEM,
        "片段：\n" + "\n---\n".join(candidates),
        "无",
    )
    snippets = [
        StyleSnippet(text=item, source_id=source_id, anonymized=True)
        for item in anonymized.snippets[:3]
    ]
    return AnalysisResult(stats=stats, profile=profile, snippets=snippets, confidence=confidence)
