import asyncio

import pytest
from pydantic import ValidationError

from app.llm.base import LLMError, LLMResult, parse_llm_output
from app.llm.fake import FakeLLM
from app.schemas.patch import PatchItemProposal, PatchProposal


def test_parse_llm_output_accepts_valid_json() -> None:
    raw = (
        '{"reply": "已补充主角", "patch": {"summary": "新增主角", "items": '
        '[{"op": "create", "kind": "entity", "payload": {"type": "character", "name": "沈砚"}}]}, '
        '"next_step": "characters"}'
    )
    result = parse_llm_output(raw)
    assert result.reply == "已补充主角"
    assert result.patch is not None
    assert result.patch.items[0].kind == "entity"
    assert result.next_step == "characters"


def test_parse_llm_output_rejects_invalid_json() -> None:
    with pytest.raises(LLMError) as exc:
        parse_llm_output("not-json")
    assert exc.value.code == "invalid_llm_output"


def test_update_item_requires_base_version() -> None:
    with pytest.raises(ValidationError):
        PatchItemProposal(
            op="update",
            kind="entity",
            target_id="abc",
            payload={"summary": "x"},
        )


def test_fake_llm_returns_queued_results() -> None:
    expected = LLMResult(reply="第一条", next_step="theme")
    llm = FakeLLM([expected])

    result = asyncio.run(llm.generate(system="s", messages=[], context="c"))

    assert result == expected
    assert llm.calls[0]["system"] == "s"


def test_patch_proposal_requires_items() -> None:
    with pytest.raises(ValidationError):
        PatchProposal(summary="空补丁", items=[])
