import asyncio
import json

from app.style.analyzer import analyze_text, split_chunks
from tests.scripted_style_llm import ScriptedStyleLLM

OBSERVATION = {
    "narrative_distance": "第三人称限知",
    "diction": "短词为主",
    "syntax": "短句为主",
    "dialogue": "对白简短",
    "imagery": "雪与灯焰",
    "pacing": "慢场景",
    "rules_do": ["动作先行"],
    "rules_dont": ["少解释"],
    "lexicon": ["雪粒"],
    "banned_phrases": ["嘴角勾起"],
}
ANONYMIZED = {"snippets": ["甲推门，风雪灌进来。", "乙没有回头，只把刀横在膝上。", "灯焰低下去，屋里安静了。"]}


def test_split_chunks_respects_paragraphs() -> None:
    text = "\n\n".join(["段落。" * 200 for _ in range(20)])
    chunks = split_chunks(text, max_chunks=12, target_size=2500)
    assert 1 <= len(chunks) <= 12
    assert all(chunk.strip() for chunk in chunks)


def test_analyze_text_single_chunk_skips_reduce() -> None:
    text = ("沈砚推门，风雪灌进来。\n“把刀放下。”他说。\n来客没有动。\n") * 80
    llm = ScriptedStyleLLM(
        jsons=[
            json.dumps(OBSERVATION, ensure_ascii=False),
            json.dumps(ANONYMIZED, ensure_ascii=False),
        ]
    )
    result = asyncio.run(analyze_text(text, llm))
    assert result.profile.rules_do == ["动作先行"]
    assert result.confidence == "low"
    assert len(result.snippets) == 3
    assert llm.calls[0]["kind"] == "json"
