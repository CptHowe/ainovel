import json

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.errors import DomainError
from app.llm.base import LLMClient, LLMError
from app.llm.prompts import GUIDED_STEPS, build_system_prompt
from app.models import ChatMessage, ChatSession, PatchItem, Project, ProposedPatch
from app.schemas.patch import PatchOut
from app.services.context import KeywordBibleRetriever


def sse(event: str, payload: dict) -> dict:
    return {"event": event, "data": json.dumps(payload, ensure_ascii=False)}


async def handle_message(
    db: Session,
    llm: LLMClient,
    project: Project,
    session_id: str,
    content: str,
) -> list[dict]:
    session = db.get(ChatSession, session_id)
    if session is None or session.project_id != project.id:
        raise DomainError("session_not_found", "会话不存在", 404)

    user_message = ChatMessage(session_id=session.id, role="user", content=content)
    db.add(user_message)
    if session.title == "新对话":
        session.title = content.strip()[:30] or "新对话"
    db.commit()
    db.refresh(user_message)

    history = list(
        db.scalars(
            select(ChatMessage)
            .where(ChatMessage.session_id == session.id)
            .order_by(ChatMessage.created_at, ChatMessage.id)
        ).all()
    )
    context = KeywordBibleRetriever().retrieve(db, project, content)
    try:
        result = await llm.generate(
            system=build_system_prompt(session.mode, session.current_step),
            messages=[{"role": item.role, "content": item.content} for item in history],
            context=context,
        )
    except LLMError as exc:
        return [
            sse("error", {"code": exc.code, "message": exc.message}),
            sse(
                "done",
                {
                    "message_id": None,
                    "session_id": session.id,
                    "patch_id": None,
                    "next_step": session.current_step,
                },
            ),
        ]

    assistant = ChatMessage(session_id=session.id, role="assistant", content=result.reply)
    db.add(assistant)
    db.flush()

    patch: ProposedPatch | None = None
    if result.patch is not None:
        patch = ProposedPatch(
            project_id=project.id,
            session_id=session.id,
            message_id=assistant.id,
            summary=result.patch.summary,
        )
        db.add(patch)
        db.flush()
        for item in result.patch.items:
            patch.items.append(
                PatchItem(
                    op=item.op,
                    kind=item.kind,
                    target_id=item.target_id,
                    base_version=item.base_version,
                    payload_json=item.payload,
                )
            )
        assistant.patch_id = patch.id

    if session.mode == "guided" and result.next_step in GUIDED_STEPS:
        session.current_step = result.next_step
    db.commit()

    events = [
        sse("tool_start", {"name": "get_project_bible"}),
        sse(
            "tool_result",
            {"name": "get_project_bible", "ok": True, "summary": "已加载项目上下文"},
        ),
        sse("message_delta", {"content": result.reply}),
    ]
    if patch is not None:
        db.refresh(patch)
        events.append(
            sse(
                "patch_created",
                {"patch": PatchOut.model_validate(patch).model_dump(mode="json")},
            )
        )
    events.append(
        sse(
            "done",
            {
                "message_id": assistant.id,
                "session_id": session.id,
                "patch_id": patch.id if patch else None,
                "next_step": session.current_step,
            },
        )
    )
    return events
