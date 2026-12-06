# ruff: noqa: E402, I001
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


Base.metadata.drop_all(engine)
Base.metadata.create_all(engine)
app = create_app(llm=ScriptedLLM())
