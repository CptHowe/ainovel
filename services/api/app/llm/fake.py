from app.llm.base import LLMError, LLMResult


class FakeLLM:
    def __init__(
        self,
        results: list[LLMResult] | None = None,
        error: LLMError | None = None,
    ) -> None:
        self.results = list(results or [])
        self.error = error
        self.calls: list[dict] = []

    async def generate(
        self,
        *,
        system: str,
        messages: list[dict[str, str]],
        context: str,
    ) -> LLMResult:
        self.calls.append({"system": system, "messages": messages, "context": context})
        if self.error is not None:
            raise self.error
        if self.results:
            return self.results.pop(0)
        return LLMResult(reply="已记录。", patch=None, next_step=None)
