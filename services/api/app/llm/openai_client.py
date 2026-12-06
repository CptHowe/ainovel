import asyncio

from openai import (
    APIConnectionError,
    APITimeoutError,
    AsyncOpenAI,
    InternalServerError,
    RateLimitError,
)

from app.config import Settings
from app.llm.base import LLMError, LLMResult, parse_llm_output

TRANSIENT_ERRORS = (APITimeoutError, APIConnectionError, RateLimitError, InternalServerError)


class OpenAICompatibleLLM:
    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self._client: AsyncOpenAI | None = None

    def _get_client(self) -> AsyncOpenAI:
        if not self.settings.llm_api_key:
            raise LLMError("llm_not_configured", "请通过环境变量配置 LLM_API_KEY")
        if self._client is None:
            self._client = AsyncOpenAI(
                api_key=self.settings.llm_api_key,
                base_url=self.settings.llm_base_url,
                timeout=self.settings.llm_timeout_seconds,
            )
        return self._client

    async def generate(
        self,
        *,
        system: str,
        messages: list[dict[str, str]],
        context: str,
    ) -> LLMResult:
        client = self._get_client()
        payload = [
            {"role": "system", "content": f"{system}\n\n项目上下文：\n{context}"},
            *messages[-20:],
        ]
        transient_attempts = 0
        repair_attempts = 0
        while True:
            try:
                response = await client.chat.completions.create(
                    model=self.settings.llm_model,
                    messages=payload,
                    temperature=self.settings.llm_temperature,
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
