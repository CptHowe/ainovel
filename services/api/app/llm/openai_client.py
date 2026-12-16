import asyncio
from collections.abc import Callable

from openai import (
    APIConnectionError,
    APITimeoutError,
    AsyncOpenAI,
    InternalServerError,
    RateLimitError,
)

from app.config import Settings
from app.llm.base import LLMError, LLMResult, parse_llm_output
from app.services.llm_config import ResolvedLLMConfig, runtime_config_from_settings

TRANSIENT_ERRORS = (APITimeoutError, APIConnectionError, RateLimitError, InternalServerError)


class OpenAICompatibleLLM:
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
            raise LLMError("llm_not_configured", "请先在右上角“模型配置”中填写 DeepSeek API Key")
        signature = (config.api_key, config.base_url, config.timeout_seconds)
        if self._client is None or self._client_signature != signature:
            self._client = AsyncOpenAI(
                api_key=config.api_key,
                base_url=config.base_url,
                timeout=config.timeout_seconds,
            )
            self._client_signature = signature
        return self._client

    async def generate(
        self,
        *,
        system: str,
        messages: list[dict[str, str]],
        context: str,
    ) -> LLMResult:
        config = self._resolve_config()
        client = self._get_client(config)
        payload = [
            {"role": "system", "content": f"{system}\n\n项目上下文：\n{context}"},
            *messages[-20:],
        ]
        transient_attempts = 0
        repair_attempts = 0
        while True:
            try:
                response = await client.chat.completions.create(
                    model=config.model,
                    messages=payload,
                    temperature=config.temperature,
                    response_format={"type": "json_object"},
                )
            except TRANSIENT_ERRORS as exc:
                transient_attempts += 1
                if transient_attempts >= 3:
                    raise LLMError("llm_unavailable", str(exc)) from exc
                await asyncio.sleep(0.5 * (2 ** (transient_attempts - 1)))
                continue

            content = response.choices[0].message.content or ""
            try:
                return parse_llm_output(content)
            except LLMError as exc:
                repair_attempts += 1
                if repair_attempts >= 3:
                    raise LLMError("invalid_llm_output", exc.message) from exc
                payload.append({"role": "assistant", "content": content})
                payload.append(
                    {
                        "role": "user",
                        "content": (
                            f"上一次输出不合法：{exc.message}。"
                            "请只输出符合约定 JSON schema 的对象，不要输出其他内容。"
                        ),
                    }
                )
