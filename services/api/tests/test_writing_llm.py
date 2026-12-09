import asyncio

from tests.scripted_writing_llm import ScriptedWritingLLM


def test_scripted_writing_llm_records_calls() -> None:
    llm = ScriptedWritingLLM(texts=["正文"], jsons=['{"ok": true}'])

    async def run() -> tuple[str, str]:
        text = await llm.generate_text(system="writer", messages=[], context="ctx")
        data = await llm.generate_json(system="critic", messages=[], context="ctx")
        return text, data

    text, data = asyncio.run(run())
    assert text == "正文"
    assert data == '{"ok": true}'
    assert [call["system"] for call in llm.calls] == ["writer", "critic"]
