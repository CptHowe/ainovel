from typing import Literal

from pydantic import BaseModel, Field


class LLMConfigOut(BaseModel):
    provider: str
    provider_label: str
    base_url: str
    model: str
    available_models: list[str]
    api_key_configured: bool
    api_key_hint: str
    api_key_source: str


class LLMConfigUpdate(BaseModel):
    provider: Literal["deepseek"] = "deepseek"
    api_key: str | None = Field(default=None, max_length=500)
    model: str | None = Field(default=None, max_length=120)
