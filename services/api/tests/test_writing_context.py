from app.models import Chapter, ChapterVersion, Entity, Event, OutlineNode, Project, Relation
from app.writing.context import build_context


def seed(db_session) -> tuple[Project, Chapter]:
    project = Project(title="雪夜", genre="武侠", tone="冷峻", pov="第三人称限知")
    db_session.add(project)
    db_session.flush()
    act = OutlineNode(project_id=project.id, kind="act", title="第一幕", order_index=1)
    db_session.add(act)
    db_session.flush()
    volume = OutlineNode(
        project_id=project.id, parent_id=act.id, kind="volume", title="第一卷", order_index=1
    )
    db_session.add(volume)
    db_session.flush()
    first = OutlineNode(
        project_id=project.id, parent_id=volume.id, kind="chapter", title="第一章", order_index=1
    )
    second = OutlineNode(
        project_id=project.id, parent_id=volume.id, kind="chapter", title="第二章", order_index=2
    )
    db_session.add_all([first, second])
    db_session.flush()

    hero = Entity(
        project_id=project.id,
        type="character",
        name="沈砚",
        aliases_json=["刀客"],
        summary="边城刀客",
        attributes_json={"personality": "沉默", "goal": "查明旧案"},
        status="confirmed",
    )
    inn = Entity(
        project_id=project.id, type="location", name="边城客栈", summary="边城客栈", status="confirmed"
    )
    db_session.add_all([hero, inn])
    db_session.flush()
    db_session.add(
        Relation(
            project_id=project.id,
            source_id=hero.id,
            target_id=inn.id,
            type="located_at",
            status="confirmed",
        )
    )
    db_session.add(
        Event(
            project_id=project.id,
            title="旧案发生",
            summary="三年前旧案",
            outline_node_id=first.id,
            status="confirmed",
        )
    )
    previous_chapter = Chapter(
        project_id=project.id,
        outline_node_id=first.id,
        title="第一章",
        summary="前章摘要",
        status="approved",
    )
    db_session.add(previous_chapter)
    db_session.flush()
    previous = ChapterVersion(
        chapter_id=previous_chapter.id,
        version=1,
        content="沈砚推门而入。" * 100,
        word_count=700,
        plan_json={},
        review_json={},
        metrics_json={},
        status="approved",
    )
    db_session.add(previous)
    db_session.flush()
    previous_chapter.approved_version_id = previous.id
    chapter = Chapter(
        project_id=project.id,
        outline_node_id=second.id,
        title="第二章",
        summary="",
        status="drafted",
    )
    db_session.add(chapter)
    db_session.commit()
    return project, chapter


def test_context_contains_relevant_entities_and_previous_tail(db_session) -> None:
    project, chapter = seed(db_session)
    pack = build_context(db_session, project, chapter, [], "加强雪夜氛围", budget=4000)
    assert "沈砚" in pack.text
    assert "边城客栈" in pack.text
    assert "加强雪夜氛围" in pack.text
    assert "沈砚推门而入" in pack.text
    assert pack.truncated == []


def test_context_respects_budget(db_session) -> None:
    project, chapter = seed(db_session)
    pack = build_context(db_session, project, chapter, [], "指示" * 2000, budget=1200)
    assert len(pack.text) <= 1600
    assert "指示" in pack.text
