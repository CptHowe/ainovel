import asyncio

from sqlalchemy import update
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session, sessionmaker

from app.models import GenerationRun, utcnow
from app.writing.orchestrator import WritingOrchestrator


def mark_interrupted_runs(session_factory: sessionmaker[Session]) -> None:
    try:
        with session_factory() as db:
            db.execute(
                update(GenerationRun)
                .where(GenerationRun.status.in_(("queued", "running")))
                .values(status="interrupted", finished_at=utcnow())
            )
            db.commit()
    except OperationalError:
        return


def start_writing_task(app, run_id: str) -> None:
    task = asyncio.create_task(
        WritingOrchestrator(app.state.writing_llm, app.state.session_factory).execute(run_id)
    )
    app.state.writing_tasks.add(task)
    task.add_done_callback(app.state.writing_tasks.discard)
