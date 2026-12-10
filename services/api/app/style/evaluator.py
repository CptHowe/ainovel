import secrets
from dataclasses import dataclass

from app.schemas.style import StyleStats
from app.style.metrics import compute_stats, distance
from app.style.prompts import PROBE_SYSTEM
from app.writing.llm import WritingLLM


@dataclass
class VariantResult:
    a_text: str
    b_text: str
    mapping: dict
    metrics: dict


def _guide_context(guide: dict) -> str:
    lines = []
    if guide.get("summary"):
        lines.append(f"风格摘要：{guide['summary']}")
    for rule in guide.get("narrative_rules", []):
        lines.append(f"- {rule}")
    for example in guide.get("style_examples", [])[:3]:
        lines.append(f"风格示例（仅参考，不得照抄）：{example}")
    for word in guide.get("lexicon", [])[:20]:
        lines.append(f"常用词：{word}")
    for rule in guide.get("anti_patterns", [])[:12]:
        lines.append(f"避免：{rule}")
    return "\n".join(lines)


async def generate_variants(
    llm: WritingLLM,
    *,
    prompt: str,
    guide: dict,
    target_stats: dict,
    target_words: int,
) -> VariantResult:
    user = f"{prompt}\n目标字数：{target_words}。只输出正文。"
    baseline = await llm.generate_text(
        system=PROBE_SYSTEM, messages=[{"role": "user", "content": user}], context=""
    )
    candidate = await llm.generate_text(
        system=PROBE_SYSTEM,
        messages=[{"role": "user", "content": user}],
        context=_guide_context(guide),
    )
    stats_a = compute_stats(baseline)
    stats_b = compute_stats(candidate)
    target = StyleStats.model_validate(target_stats)
    mapping = (
        {"a": "candidate", "b": "baseline"}
        if secrets.randbelow(2) == 0
        else {"a": "baseline", "b": "candidate"}
    )
    if mapping["a"] == "candidate":
        a_text, b_text = candidate, baseline
        a_stats, b_stats = stats_b, stats_a
    else:
        a_text, b_text = baseline, candidate
        a_stats, b_stats = stats_a, stats_b
    metrics = {
        "a_distance": distance(target, a_stats),
        "b_distance": distance(target, b_stats),
        "baseline_distance": distance(target, stats_a),
        "candidate_distance": distance(target, stats_b),
        "baseline_stats": stats_a.model_dump(),
        "candidate_stats": stats_b.model_dump(),
    }
    return VariantResult(a_text=a_text, b_text=b_text, mapping=mapping, metrics=metrics)
