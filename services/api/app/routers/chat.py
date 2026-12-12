from fastapi import APIRouter, Depends, Request, status
from sqlalchemy import select
from sqlalchemy.orm import Session
from sse_starlette.sse import EventSourceResponse

from app.db import get_db
from app.errors import DomainError
from app.llm.prompts import GUIDED_STEPS
from app.models import ChatMessage, ChatSession, Project, ProposedPatch
from app.routers.projects import get_project
from app.schemas.chat import (
    MessageIn,
    MessageOut,
    SessionCreate,
    SessionDetail,
    SessionOut,
    SessionPatch,
)
from app.schemas.patch import PatchOut
from app.services.chat_service import handle_message

router = APIRouter(prefix="/api/projects/{project_id}/chat", tags=["chat"])


@router.post("/sessions", response_model=SessionOut, status_code=status.HTTP_201_CREATED)
def create_session(
    payload: SessionCreate,
    project: Project = Depends(get_project),
    db: Session = Depends(get_db),
) -> ChatSession:
    session = ChatSession(
        project_id=project.id,
        mode=payload.mode,
        title=payload.title,
        current_step=GUIDED_STEPS[0] if payload.mode == "guided" else "",
    )
    db.add(session)
    db.commit()
    db.refresh(session)
    return session


@router.get("/sessions", response_model=list[SessionOut])
def list_sessions(
    include_archived: bool = False,
    project: Project = Depends(get_project),
    db: Session = Depends(get_db),
) -> list[ChatSession]:
    query = select(ChatSession).where(ChatSession.project_id == project.id)
    if not include_archived:
        query = query.where(ChatSession.archived.is_(False))
    return list(
        db.scalars(
            query.order_by(ChatSession.updated_at.desc(), ChatSession.id.desc())
        ).all()
    )


@router.get("/sessions/{session_id}", response_model=SessionDetail)
def get_session(
    session_id: str,
    project: Project = Depends(get_project),
    db: Session = Depends(get_db),
) -> SessionDetail:
    session = db.get(ChatSession, session_id)
    if session is None or session.project_id != project.id:
        raise DomainError("session_not_found", "会话不存在", 404)
    messages = list(
        db.scalars(
            select(ChatMessage)
            .where(ChatMessage.session_id == session.id)
            .order_by(ChatMessage.created_at, ChatMessage.id)
        ).all()
    )
    pending = db.scalar(
        select(ProposedPatch)
        .where(ProposedPatch.session_id == session.id, ProposedPatch.status == "pending")
        .order_by(ProposedPatch.created_at.desc())
    )
    return SessionDetail(
        **SessionOut.model_validate(session).model_dump(),
        messages=[MessageOut.model_validate(message) for message in messages],
        pending_patch=PatchOut.model_validate(pending) if pending is not None else None,
    )


@router.patch("/sessions/{session_id}", response_model=SessionOut)
def update_session(
    session_id: str,
    payload: SessionPatch,
    project: Project = Depends(get_project),
    db: Session = Depends(get_db),
) -> ChatSession:
    session = db.get(ChatSession, session_id)
    if session is None or session.project_id != project.id:
        raise DomainError("session_not_found", "会话不存在", 404)
    if payload.title is not None:
        session.title = payload.title.strip()
    if payload.archived is not None:
        session.archived = payload.archived
    db.commit()
    db.refresh(session)
    return session


@router.delete("/sessions/{session_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_session(
    session_id: str,
    project: Project = Depends(get_project),
    db: Session = Depends(get_db),
) -> None:
    session = db.get(ChatSession, session_id)
    if session is None or session.project_id != project.id:
        raise DomainError("session_not_found", "会话不存在", 404)
    db.delete(session)
    db.commit()


@router.post("/sessions/{session_id}/messages")
async def send_message(
    session_id: str,
    payload: MessageIn,
    request: Request,
    project: Project = Depends(get_project),
    db: Session = Depends(get_db),
):
    llm = request.app.state.llm
    if llm is None:
        raise DomainError("llm_not_configured", "LLM 未配置", 503)
    events = await handle_message(db, llm, project, session_id, payload.content)

    async def event_stream():
        for event in events:
            yield event

    return EventSourceResponse(event_stream(), sep="\n", ping=3600)
