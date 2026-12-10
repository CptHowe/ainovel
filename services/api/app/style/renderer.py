from app.schemas.style import (
    StyleGuidePayload,
    StyleProfile,
    StyleSnippet,
    StyleStats,
)


def render_style_guide(
    asset_id: str,
    version: int,
    name: str,
    stats: StyleStats,
    profile: StyleProfile,
    snippets: list[StyleSnippet],
    target_words: int | None = None,
) -> StyleGuidePayload:
    lower = max(8, int(stats.sentence_mean - max(stats.sentence_stdev, 5)))
    upper = min(45, int(stats.sentence_mean + max(stats.sentence_stdev, 5)))
    if lower >= upper:
        lower, upper = 8, 45
    ratio_low = max(0.05, round(stats.dialogue_ratio - 0.1, 2))
    ratio_high = min(0.8, round(stats.dialogue_ratio + 0.1, 2))
    return StyleGuidePayload(
        name=name,
        source=f"style_asset:{asset_id}@v{version}",
        summary=profile.summary[:300],
        narrative_rules=profile.rules_do[:12],
        style_examples=[item.text[:200] for item in snippets[:3]],
        lexicon=profile.lexicon[:20],
        anti_patterns=profile.rules_dont[:12],
        banned_phrases=profile.banned_phrases[:30],
        dialogue_ratio=(ratio_low, ratio_high),
        sentence_length=(float(lower), float(upper)),
        target_words=target_words,
    )
