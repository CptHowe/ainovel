from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.config import get_settings
from app.errors import DomainError
from app.llm.base import LLMClient
from app.llm.openai_client import OpenAICompatibleLLM
from app.routers import (
    chapters,
    chat,
    entities,
    events,
    export,
    graph,
    outline,
    patches,
    projects,
    relations,
)


def create_app(llm: LLMClient | None = None) -> FastAPI:
    settings = get_settings()
    app = FastAPI(title="AI Novel API", version="0.1.0")
    app.add_middleware(
        CORSMiddleware,
        allow_origins=[settings.web_origin],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    app.state.llm = llm or OpenAICompatibleLLM(settings)

    @app.exception_handler(DomainError)
    async def handle_domain_error(_request: Request, exc: DomainError) -> JSONResponse:
        detail = {"code": exc.code, "message": exc.message}
        detail.update(exc.extra)
        return JSONResponse(status_code=exc.status_code, content={"detail": detail})

    @app.get("/health", tags=["system"])
    def health() -> dict[str, str]:
        return {"status": "ok", "version": "0.1.0"}

    app.include_router(projects.router)
    app.include_router(entities.router)
    app.include_router(relations.router)
    app.include_router(events.router)
    app.include_router(outline.router)
    app.include_router(chapters.router)
    app.include_router(patches.router)
    app.include_router(chat.router)
    app.include_router(graph.router)
    app.include_router(export.router)
    return app


app = create_app()
