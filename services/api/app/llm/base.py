from typing import Protocol

from pydantic import BaseModel, ValidationError

from app.schemas.patch import PatchProposal


class LLMResult(BaseModel):
    reply: str
    patch: PatchProposal | None = None
    next_step: str | None = None


class LLMError(Exception):
    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code
        self.message = message


class LLMClient(Protocol):
    async def generate(
        self,
        *,
        system: str,
        messages: list[dict[str, str]],
        context: str,
    ) -> LLMResult: ...


def parse_llm_output(raw: str) -> LLMResult:
    try:
        return LLMResult.model_validate_json(raw)
    except ValidationError as exc:
        raise LLMError("invalid_llm_output", str(exc)) from exc
