import asyncio
from collections.abc import Callable
from typing import Protocol

from openai import (
    APIConnectionError,
    APITimeoutError,
    AsyncOpenAI,
    InternalServerError,
    RateLimitError,
)

from app.config import Settings
from app.services.llm_config import ResolvedLLMConfig, runtime_config_from_settings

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
    def __init__(
        self,
        settings: Settings,
        config_provider: Callable[[], ResolvedLLMConfig] | None = None,
    ) -> None:
        self.settings = settings
        self._config_provider = config_provider
        self._client: AsyncOpenAI | None = None
        self._client_signature: tuple[str, str, int] | None = None

    def _resolve_config(self) -> ResolvedLLMConfig:
        if self._config_provider is not None:
            return self._config_provider()
        return runtime_config_from_settings(self.settings)

    def _get_client(self, config: ResolvedLLMConfig) -> AsyncOpenAI:
        if not config.api_key:
            raise WritingLLMError(
                "llm_not_configured", "请先在右上角“模型配置”中填写 DeepSeek API Key"
            )
        signature = (config.api_key, config.base_url, config.timeout_seconds)
        if self._client is None or self._client_signature != signature:
            self._client = AsyncOpenAI(
                api_key=config.api_key,
                base_url=config.base_url,
                timeout=config.timeout_seconds,
            )
            self._client_signature = signature
        return self._client

    async def _create(
        self,
        *,
        system: str,
        messages: list[dict[str, str]],
        context: str,
        json_mode: bool,
    ) -> str:
        config = self._resolve_config()
        client = self._get_client(config)
        payload = [
            {"role": "system", "content": f"{system}\n\n背景资料：\n{context}"},
            *messages[-20:],
        ]
        attempts = 0
        while True:
            try:
                response = await client.chat.completions.create(
                    model=config.model,
                    messages=payload,
                    temperature=0.3 if json_mode else config.temperature,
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
