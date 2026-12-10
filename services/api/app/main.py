from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.config import get_settings
from app.db import SessionLocal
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
    runs,
    style,
)
from app.style.runner import mark_interrupted_style_jobs
from app.style.sources import cleanup_orphan_temp_files
from app.writing.llm import OpenAIWritingLLM, WritingLLM
from app.writing.runner import mark_interrupted_runs


def create_app(
    llm: LLMClient | None = None,
    writing_llm: WritingLLM | None = None,
    style_llm: WritingLLM | None = None,
    session_factory=None,
) -> FastAPI:
    settings = get_settings()
    factory = session_factory or SessionLocal

    @asynccontextmanager
    async def lifespan(application: FastAPI):
        mark_interrupted_runs(factory)
        mark_interrupted_style_jobs(factory)
        cleanup_orphan_temp_files()
        yield
        for task in list(application.state.writing_tasks):
            task.cancel()
        for task in list(application.state.style_tasks):
            task.cancel()

    app = FastAPI(title="AI Novel API", version="0.1.0", lifespan=lifespan)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=[settings.web_origin],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    app.state.settings = settings
    app.state.session_factory = factory
    app.state.llm = llm or OpenAICompatibleLLM(settings)
    app.state.writing_llm = writing_llm or OpenAIWritingLLM(settings)
    app.state.writing_tasks = set()
    app.state.style_llm = style_llm or OpenAIWritingLLM(settings)
    app.state.style_tasks = set()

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
    app.include_router(runs.router)
    app.include_router(patches.router)
    app.include_router(chat.router)
    app.include_router(graph.router)
    app.include_router(export.router)
    app.include_router(style.router)
    return app


app = create_app()
