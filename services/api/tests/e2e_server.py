# ruff: noqa: E402, I001
import json
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
os.environ["DATABASE_URL"] = f"sqlite:///{ROOT / 'data' / 'e2e.db'}"

from app.db import Base, engine  # noqa: E402
from app.llm.base import LLMResult  # noqa: E402
from app.main import create_app  # noqa: E402
from app.schemas.patch import PatchItemProposal, PatchProposal  # noqa: E402


class ScriptedLLM:
    async def generate(self, *, system: str, messages: list[dict[str, str]], context: str):
        last = messages[-1]["content"] if messages else ""
        if "主角" in last:
            return LLMResult(
                reply="已为主角生成设定。",
                patch=PatchProposal(
                    summary="新增主角沈砚",
                    items=[
                        PatchItemProposal(
                            op="create",
                            kind="entity",
                            payload={
                                "type": "character",
                                "name": "沈砚",
                                "summary": "边城出身的刀客",
                                "aliases_json": [],
                                "attributes_json": {},
                                "status": "draft",
                            },
                        )
                    ],
                ),
                next_step="characters",
            )
        return LLMResult(reply="已记录。", patch=None, next_step=None)


class ScriptedWritingLLM:
    def __init__(self) -> None:
        self.plan = {
            "title": "第一章",
            "summary": "沈砚在客栈识破来客。",
            "scenes": [
                {
                    "title": f"场景{i}",
                    "goal": "目标",
                    "conflict": "冲突",
                    "turn": "转折",
                    "pov": "沈砚",
                    "location": "客栈",
                    "beats": [],
                    "estimated_words": 900,
                }
                for i in range(3)
            ],
        }
        self.draft = (
            "沈砚推门，风雪从门缝里灌进来，灯焰歪了一下。\n"
            "“把刀放下。”他说。\n"
            "来客没有动，只是把双手放在桌面上。\n"
        ) * 70

    async def generate_text(
        self, *, system: str, messages: list[dict[str, str]], context: str
    ) -> str:
        return self.draft

    async def generate_json(
        self, *, system: str, messages: list[dict[str, str]], context: str
    ) -> str:
        if "章节导演" in system:
            return json.dumps(self.plan, ensure_ascii=False)
        if "小说编辑" in system:
            return json.dumps(
                {"score": 4.2, "dimensions": {}, "issues": [], "revision_brief": ""},
                ensure_ascii=False,
            )
        if "连续性" in system:
            return json.dumps({"ok": True, "issues": []}, ensure_ascii=False)
        return json.dumps({"summary": "", "items": []}, ensure_ascii=False)


class ScriptedStyleLLM:
    def __init__(self) -> None:
        self.observation = {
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
        self.anonymized = {"snippets": ["甲推门，风雪灌进来。", "乙没有回头。", "灯焰低下去。"]}

    async def generate_text(
        self, *, system: str, messages: list[dict[str, str]], context: str
    ) -> str:
        if "风格" in context:
            return "风格化正文。" * 80
        return "基线正文。" * 80

    async def generate_json(
        self, *, system: str, messages: list[dict[str, str]], context: str
    ) -> str:
        if "匿名化" in system:
            return json.dumps(self.anonymized, ensure_ascii=False)
        if "合并多个" in system:
            return json.dumps(
                {**self.observation, "summary": "冷峻短句", "confidence": "high"},
                ensure_ascii=False,
            )
        return json.dumps(self.observation, ensure_ascii=False)


Base.metadata.drop_all(engine)
Base.metadata.create_all(engine)
app = create_app(
    llm=ScriptedLLM(),
    writing_llm=ScriptedWritingLLM(),
    style_llm=ScriptedStyleLLM(),
)
