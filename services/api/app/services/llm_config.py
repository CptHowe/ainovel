from dataclasses import dataclass

from sqlalchemy.orm import Session, sessionmaker

from app.config import Settings
from app.models import LLMConfig
from app.schemas.llm_config import LLMConfigOut

DEFAULT_CONFIG_ID = "default"
DEFAULT_PROVIDER = "deepseek"


@dataclass(frozen=True)
class LLMProviderSpec:
    key: str
    label: str
    base_url: str
    models: tuple[str, ...]
    default_model: str


PROVIDERS: dict[str, LLMProviderSpec] = {
    "deepseek": LLMProviderSpec(
        key="deepseek",
        label="DeepSeek",
        base_url="https://api.deepseek.com",
        models=("deepseek-flash", "deepseek-v4-pro"),
        default_model="deepseek-flash",
    ),
}


@dataclass(frozen=True)
class ResolvedLLMConfig:
    provider: str
    base_url: str
    api_key: str
    model: str
    temperature: float
    timeout_seconds: int
    api_key_source: str


def get_provider(provider: str) -> LLMProviderSpec:
    return PROVIDERS.get(provider, PROVIDERS[DEFAULT_PROVIDER])


def runtime_config_from_settings(settings: Settings) -> ResolvedLLMConfig:
    return ResolvedLLMConfig(
        provider=DEFAULT_PROVIDER,
        base_url=settings.llm_base_url,
        api_key=settings.llm_api_key,
        model=settings.llm_model,
        temperature=settings.llm_temperature,
        timeout_seconds=settings.llm_timeout_seconds,
        api_key_source="environment" if settings.llm_api_key else "none",
    )


def resolve_llm_config(db: Session | None, settings: Settings) -> ResolvedLLMConfig:
    row = db.get(LLMConfig, DEFAULT_CONFIG_ID) if db is not None else None
    if row is None:
        return runtime_config_from_settings(settings)

    provider = get_provider(row.provider)
    if row.api_key:
        api_key, source = row.api_key, "database"
    elif settings.llm_api_key:
        api_key, source = settings.llm_api_key, "environment"
    else:
        api_key, source = "", "none"
    model = row.model if row.model in provider.models else provider.default_model
    return ResolvedLLMConfig(
        provider=provider.key,
        base_url=provider.base_url,
        api_key=api_key,
        model=model,
        temperature=settings.llm_temperature,
        timeout_seconds=settings.llm_timeout_seconds,
        api_key_source=source,
    )


def load_runtime_llm_config(
    session_factory: sessionmaker[Session], settings: Settings
) -> ResolvedLLMConfig:
    with session_factory() as db:
        return resolve_llm_config(db, settings)


def mask_api_key(api_key: str) -> str:
    if not api_key:
        return ""
    tail = api_key[-4:] if len(api_key) >= 4 else ""
    return f"****{tail}"


def build_llm_config_out(db: Session, settings: Settings) -> LLMConfigOut:
    row = db.get(LLMConfig, DEFAULT_CONFIG_ID)
    provider = get_provider(row.provider if row is not None else DEFAULT_PROVIDER)
    resolved = resolve_llm_config(db, settings)
    return LLMConfigOut(
        provider=provider.key,
        provider_label=provider.label,
        base_url=provider.base_url,
        model=row.model if row is not None and row.model in provider.models else provider.default_model,
        available_models=list(provider.models),
        api_key_configured=bool(resolved.api_key),
        api_key_hint=mask_api_key(row.api_key) if row is not None else "",
        api_key_source=resolved.api_key_source,
    )
