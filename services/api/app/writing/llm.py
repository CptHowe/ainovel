import asyncio
from typing import Protocol

from openai import (
    APIConnectionError,
    APITimeoutError,
    AsyncOpenAI,
    InternalServerError,
    RateLimitError,
)

from app.config import Settings

TRANSIENT_ERRORS = (APITimeoutError, APIConnectionError, RateLimitError, InternalServerError)


class WritingLLMError(Exception):
    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code
        self.message = message


class WritingLLM(Protocol):
    async def generate_text(
        self, *, system: str, messages: list[dict[str, str]], context: str
    ) -> str: ...

    async def generate_json(
        self, *, system: str, messages: list[dict[str, str]], context: str
    ) -> str: ...


class OpenAIWritingLLM:
    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self._client: AsyncOpenAI | None = None

    def _get_client(self) -> AsyncOpenAI:
        if not self.settings.llm_api_key:
            raise WritingLLMError("llm_not_configured", "请通过环境变量配置 LLM_API_KEY")
        if self._client is None:
            self._client = AsyncOpenAI(
                api_key=self.settings.llm_api_key,
                base_url=self.settings.llm_base_url,
                timeout=self.settings.llm_timeout_seconds,
            )
        return self._client

    async def _create(
        self,
        *,
        system: str,
        messages: list[dict[str, str]],
        context: str,
        json_mode: bool,
    ) -> str:
        client = self._get_client()
        payload = [
            {"role": "system", "content": f"{system}\n\n背景资料：\n{context}"},
            *messages[-20:],
        ]
        attempts = 0
        while True:
            try:
                response = await client.chat.completions.create(
                    model=self.settings.llm_model,
                    messages=payload,
                    temperature=0.3 if json_mode else self.settings.llm_temperature,
                    **({"response_format": {"type": "json_object"}} if json_mode else {}),
                )
            except TRANSIENT_ERRORS as exc:
                attempts += 1
                if attempts >= 3:
                    raise WritingLLMError("llm_unavailable", str(exc)) from exc
                await asyncio.sleep(0.5 * (2 ** (attempts - 1)))
                continue
            return response.choices[0].message.content or ""

    async def generate_text(
        self, *, system: str, messages: list[dict[str, str]], context: str
    ) -> str:
        return await self._create(
            system=system, messages=messages, context=context, json_mode=False
        )

    async def generate_json(
        self, *, system: str, messages: list[dict[str, str]], context: str
    ) -> str:
        return await self._create(
            system=system, messages=messages, context=context, json_mode=True
        )
