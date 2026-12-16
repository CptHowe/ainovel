from fastapi import APIRouter, Depends, Request
from sqlalchemy.orm import Session

from app.db import get_db
from app.errors import DomainError
from app.models import LLMConfig
from app.schemas.llm_config import LLMConfigOut, LLMConfigUpdate
from app.services.llm_config import (
    DEFAULT_CONFIG_ID,
    build_llm_config_out,
    get_provider,
)

router = APIRouter(prefix="/api/settings", tags=["settings"])


@router.get("/llm", response_model=LLMConfigOut)
def get_llm_config(request: Request, db: Session = Depends(get_db)) -> LLMConfigOut:
    return build_llm_config_out(db, request.app.state.settings)


@router.put("/llm", response_model=LLMConfigOut)
def update_llm_config(
    payload: LLMConfigUpdate,
    request: Request,
    db: Session = Depends(get_db),
) -> LLMConfigOut:
    provider = get_provider(payload.provider)
    row = db.get(LLMConfig, DEFAULT_CONFIG_ID)
    if row is None:
        row = LLMConfig(
            id=DEFAULT_CONFIG_ID,
            provider=provider.key,
            api_key="",
            base_url=provider.base_url,
            model=provider.default_model,
        )
        db.add(row)
    row.provider = provider.key
    row.base_url = provider.base_url
    if payload.model is not None:
        model = payload.model.strip()
        if model not in provider.models:
            raise DomainError("invalid_llm_model", "不支持的模型", 422)
        row.model = model
    if not row.model:
        row.model = provider.default_model
    if payload.api_key is not None:
        row.api_key = payload.api_key.strip()
    db.commit()
    db.refresh(row)
    return build_llm_config_out(db, request.app.state.settings)
