import asyncio


class ScriptedWritingLLM:
    def __init__(
        self,
        texts: list[str] | None = None,
        jsons: list[str] | None = None,
        error: Exception | None = None,
        delay: float = 0.0,
    ) -> None:
        self.texts = list(texts or [])
        self.jsons = list(jsons or [])
        self.error = error
        self.delay = delay
        self.calls: list[dict] = []

    async def generate_text(
        self, *, system: str, messages: list[dict[str, str]], context: str
    ) -> str:
        self.calls.append(
            {"kind": "text", "system": system, "messages": messages, "context": context}
        )
        if self.error:
            raise self.error
        if self.delay:
            await asyncio.sleep(self.delay)
        return self.texts.pop(0)

    async def generate_json(
        self, *, system: str, messages: list[dict[str, str]], context: str
    ) -> str:
        self.calls.append(
            {"kind": "json", "system": system, "messages": messages, "context": context}
        )
        if self.error:
            raise self.error
        if self.delay:
            await asyncio.sleep(self.delay)
        return self.jsons.pop(0)
