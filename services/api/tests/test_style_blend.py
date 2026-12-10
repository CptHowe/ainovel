from app.schemas.style import StyleProfile, StyleSnippet, StyleStats
from app.style.blender import blend_style
from app.style.renderer import render_style_guide


def make_profile(summary: str, rule: str) -> StyleProfile:
    return StyleProfile(
        summary=summary,
        narrative_distance="第三人称",
        diction="短词",
        syntax="短句",
        dialogue="简短",
        imagery="雪",
        pacing="慢",
        rules_do=[rule],
        rules_dont=["少解释"],
        lexicon=["雪粒"],
        banned_phrases=["嘴角勾起"],
        confidence="high",
    )


def test_render_style_guide_limits_examples_and_fields() -> None:
    stats = StyleStats(sentence_mean=16, sentence_stdev=6, dialogue_ratio=0.3)
    profile = make_profile("冷峻", "动作先行")
    snippets = [StyleSnippet(text="片段" * 120) for _ in range(5)]
    guide = render_style_guide("asset-1", 2, "冷峻", stats, profile, snippets)
    assert guide.source == "style_asset:asset-1@v2"
    assert len(guide.style_examples) == 3
    assert all(len(item) <= 200 for item in guide.style_examples)
    assert guide.narrative_rules == ["动作先行"]
    assert guide.anti_patterns == ["少解释"]


def test_blend_weights_profiles_and_snippets() -> None:
    first = (make_profile("冷峻", "动作先行"), StyleStats(sentence_mean=10, dialogue_ratio=0.2), [StyleSnippet(text="A")])
    second = (make_profile("疏离", "少用形容词"), StyleStats(sentence_mean=20, dialogue_ratio=0.4), [StyleSnippet(text="B")])
    result = blend_style("混合", [(first, 0.75), (second, 0.25)])
    assert result.stats.sentence_mean == 12.5
    assert "冷峻" in result.profile.summary and "疏离" in result.profile.summary
    assert result.profile.rules_do[0] == "动作先行"
    assert result.snippets[0].text == "A"
    assert result.guide.name == "混合"
