import asyncio
import json

from sqlalchemy.orm import sessionmaker

from app.models import (
    Chapter,
    ChapterVersion,
    GenerationRun,
    GenerationStep,
    OutlineNode,
    Project,
    ProposedPatch,
)
from app.writing.orchestrator import WritingOrchestrator
from tests.scripted_writing_llm import ScriptedWritingLLM


def seed_run(engine, db_session) -> tuple[str, str]:
    project = Project(title="雪夜", genre="武侠")
    db_session.add(project)
    db_session.flush()
    node = OutlineNode(project_id=project.id, kind="chapter", title="第一章 雪夜")
    db_session.add(node)
    db_session.flush()
    chapter = Chapter(
        project_id=project.id,
        outline_node_id=node.id,
        title="第一章 雪夜",
        target_words=1600,
    )
    db_session.add(chapter)
    db_session.flush()
    run = GenerationRun(
        project_id=project.id,
        chapter_id=chapter.id,
        config_json={"target_words": 1600, "max_revision_rounds": 2, "context_budget": 8000},
    )
    db_session.add(run)
    db_session.commit()
    return run.id, chapter.id


def test_orchestrator_happy_path(engine, db_session) -> None:
    run_id, chapter_id = seed_run(engine, db_session)
    plan = {
        "title": "雪夜",
        "summary": "沈砚在客栈识破来客身份。",
        "scenes": [
            {
                "title": "客栈试探",
                "goal": "确认来客身份",
                "conflict": "不能暴露旧身份",
                "turn": "旧刀出现",
                "pov": "沈砚",
                "location": "边城客栈",
                "beats": ["雪夜投宿", "旧刀出鞘"],
                "estimated_words": 500,
            },
            {
                "title": "刀光",
                "goal": "逼退来客",
                "conflict": "伤势未愈",
                "turn": "来客留下线索",
                "pov": "沈砚",
                "location": "边城客栈",
                "beats": ["拔刀", "追赶"],
                "estimated_words": 500,
            },
            {
                "title": "线索",
                "goal": "确认旧案",
                "conflict": "线索指向故人",
                "turn": "决定前往雪原",
                "pov": "沈砚",
                "location": "边城客栈",
                "beats": ["查看刀鞘", "望向雪原"],
                "estimated_words": 500,
            },
        ],
    }
    draft = "沈砚推门。\n" + "风雪灌进来，灯焰歪了一下。" * 120
    critic = {
        "score": 4.2,
        "dimensions": {
            "plot": 4,
            "character": 4,
            "scene": 4,
            "dialogue": 4,
            "rhythm": 4,
            "consistency": 4,
            "anti_ai": 4,
        },
        "issues": [],
        "revision_brief": "",
    }
    continuity = {"ok": True, "issues": []}
    curator = {
        "summary": "新增事件：雪夜试探",
        "items": [
            {
                "op": "create",
                "kind": "event",
                "payload": {
                    "title": "雪夜试探",
                    "summary": "沈砚识破来客",
                    "time_precision": "unknown",
                    "participants": [],
                },
            }
        ],
    }
    llm = ScriptedWritingLLM(
        texts=[draft],
        jsons=[
            json.dumps(plan, ensure_ascii=False),
            json.dumps(critic, ensure_ascii=False),
            json.dumps(continuity, ensure_ascii=False),
            json.dumps(curator, ensure_ascii=False),
        ],
    )
    factory = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)
    asyncio.run(WritingOrchestrator(llm, factory).execute(run_id))

    with factory() as db:
        run = db.get(GenerationRun, run_id)
        chapter = db.get(Chapter, chapter_id)
        version = db.query(ChapterVersion).filter(ChapterVersion.chapter_id == chapter_id).one()
        steps = db.query(GenerationStep).filter(GenerationStep.run_id == run_id).all()
        patch = db.query(ProposedPatch).filter(ProposedPatch.run_id == run_id).one()
    assert run.status == "succeeded"
    assert run.progress == 100
    assert chapter.status == "drafted"
    assert version.status == "draft"
    assert version.content.strip()
    assert len(steps) >= 5
    assert patch.source == "writing"
