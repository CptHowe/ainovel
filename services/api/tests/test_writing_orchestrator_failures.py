import asyncio
import json

from sqlalchemy.orm import sessionmaker

from app.models import Chapter, ChapterVersion, GenerationRun, OutlineNode, Project
from app.writing.llm import WritingLLMError
from app.writing.orchestrator import WritingOrchestrator
from tests.scripted_writing_llm import ScriptedWritingLLM


def make_run(engine, db_session) -> tuple[str, str]:
    project = Project(title="修订测试")
    db_session.add(project)
    db_session.flush()
    node = OutlineNode(project_id=project.id, kind="chapter", title="第一章")
    db_session.add(node)
    db_session.flush()
    chapter = Chapter(project_id=project.id, outline_node_id=node.id, title="第一章")
    db_session.add(chapter)
    db_session.flush()
    run = GenerationRun(
        project_id=project.id,
        chapter_id=chapter.id,
        config_json={"target_words": 3000, "max_revision_rounds": 1, "context_budget": 8000},
    )
    db_session.add(run)
    db_session.commit()
    return run.id, chapter.id


PLAN = {
    "title": "第一章",
    "summary": "概要",
    "scenes": [
        {
            "title": f"场景{i}",
            "goal": "目标",
            "conflict": "冲突",
            "turn": "转折",
            "pov": "沈砚",
            "location": "客栈",
            "beats": [],
            "estimated_words": 900,
        }
        for i in range(3)
    ],
}
LOW = {
    "score": 3.0,
    "dimensions": {},
    "issues": [
        {
            "severity": "major",
            "category": "dialogue",
            "quote": "原文",
            "suggestion": "改",
        }
    ],
    "revision_brief": "修订",
}
HIGH = {"score": 4.3, "dimensions": {}, "issues": [], "revision_brief": ""}
OK = {"ok": True, "issues": []}
EMPTY = {"summary": "", "items": []}


def test_revision_loop_replaces_text(engine, db_session) -> None:
    run_id, chapter_id = make_run(engine, db_session)
    llm = ScriptedWritingLLM(
        texts=["初稿" * 800, "修订稿" * 800],
        jsons=[
            json.dumps(PLAN, ensure_ascii=False),
            json.dumps(LOW, ensure_ascii=False),
            json.dumps(OK),
            json.dumps(LOW, ensure_ascii=False),
            json.dumps(OK),
            json.dumps(EMPTY),
        ],
    )
    factory = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)
    asyncio.run(WritingOrchestrator(llm, factory).execute(run_id))
    with factory() as db:
        version = db.query(ChapterVersion).filter(ChapterVersion.chapter_id == chapter_id).one()
        assert version.content.startswith("修订稿")
    assert [call["kind"] for call in llm.calls].count("text") == 2


def test_cancel_stops_before_draft(engine, db_session) -> None:
    run_id, _ = make_run(engine, db_session)
    with sessionmaker(bind=engine)() as db:
        db.get(GenerationRun, run_id).cancel_requested = True
        db.commit()
    llm = ScriptedWritingLLM()
    factory = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)
    asyncio.run(WritingOrchestrator(llm, factory).execute(run_id))
    with factory() as db:
        assert db.get(GenerationRun, run_id).status == "cancelled"
    assert llm.calls == []


def test_llm_failure_marks_run_failed(engine, db_session) -> None:
    run_id, _ = make_run(engine, db_session)
    llm = ScriptedWritingLLM(error=WritingLLMError("llm_unavailable", "断网"))
    factory = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)
    asyncio.run(WritingOrchestrator(llm, factory).execute(run_id))
    with factory() as db:
        run = db.get(GenerationRun, run_id)
        assert run.status == "failed"
        assert run.error_code == "llm_unavailable"
