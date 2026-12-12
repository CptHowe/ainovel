from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

ROOT_DIR = Path(__file__).resolve().parents[3]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=ROOT_DIR / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    llm_base_url: str = "https://api.openai.com/v1"
    llm_api_key: str = ""
    llm_model: str = "gpt-4o-mini"
    llm_temperature: float = 0.7
    llm_timeout_seconds: int = 60
    database_url: str = f"sqlite:///{ROOT_DIR / 'data' / 'ainovel.db'}"
    api_port: int = 8000
    web_origin: str = "http://127.0.0.1:3000"
    exports_dir: str = str(ROOT_DIR / "data" / "exports")
    export_keep_count: int = 50
    export_retention_days: int = 30
    corpus_dir: str = str(ROOT_DIR / "data" / "corpus")


@lru_cache
def get_settings() -> Settings:
    return Settings()
