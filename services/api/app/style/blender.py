from dataclasses import dataclass

from app.schemas.style import StyleGuidePayload, StyleProfile, StyleSnippet, StyleStats
from app.style.metrics import merge_stats
from app.style.renderer import render_style_guide


@dataclass
class BlendResult:
    stats: StyleStats
    profile: StyleProfile
    snippets: list[StyleSnippet]
    confidence: str
    guide: StyleGuidePayload


def _dedupe(items: list[str], limit: int) -> list[str]:
    seen: set[str] = set()
    result: list[str] = []
    for item in items:
        if item and item not in seen:
            seen.add(item)
            result.append(item)
        if len(result) >= limit:
            break
    return result


def blend_style(
    name: str,
    components: list[tuple[tuple[StyleProfile, StyleStats, list[StyleSnippet]], float]],
) -> BlendResult:
    total = sum(weight for _, weight in components)
    normalized = [(item, weight / total) for item, weight in components]
    stats = merge_stats([(item[1], weight) for item, weight in normalized])

    ordered = sorted(normalized, key=lambda pair: -pair[1])
    top_profile = ordered[0][0][0]
    rules_do = _dedupe(
        [rule for (profile, _, _), _ in ordered for rule in profile.rules_do], 12
    )
    rules_dont = _dedupe(
        [rule for (profile, _, _), _ in ordered for rule in profile.rules_dont], 12
    )
    lexicon = _dedupe(
        [word for (profile, _, _), _ in ordered for word in profile.lexicon], 20
    )
    banned = _dedupe(
        [word for (profile, _, _), _ in ordered for word in profile.banned_phrases], 30
    )
    parts = [
        f"{profile.summary[:60]}({int(weight * 100)}%)"
        for (profile, _, _), weight in ordered
    ]
    profile = StyleProfile(
        summary="融合 " + "、".join(parts),
        narrative_distance=top_profile.narrative_distance,
        diction=top_profile.diction,
        syntax=top_profile.syntax,
        dialogue=top_profile.dialogue,
        imagery=top_profile.imagery,
        pacing=top_profile.pacing,
        rules_do=rules_do,
        rules_dont=rules_dont,
        lexicon=lexicon,
        banned_phrases=banned,
        confidence=min(
            (item[0].confidence for item, _ in normalized),
            key=lambda value: {"low": 0, "medium": 1, "high": 2}.get(value, 0),
        ),
    )
    snippets: list[StyleSnippet] = []
    for (_, _, items), _ in ordered:
        for snippet in items:
            if len(snippets) < 3:
                snippets.append(snippet)
    guide = render_style_guide("", 1, name, stats, profile, snippets)
    return BlendResult(
        stats=stats,
        profile=profile,
        snippets=snippets,
        confidence=profile.confidence,
        guide=guide,
    )
