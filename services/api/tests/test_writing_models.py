from sqlalchemy import inspect
from sqlalchemy.exc import IntegrityError

from app.models import Chapter, OutlineNode, Project, ProposedPatch


def test_writing_tables_exist(engine) -> None:
    names = set(inspect(engine).get_table_names())
    assert {
        "chapters",
        "scenes",
        "chapter_versions",
        "generation_runs",
        "generation_steps",
    } <= names


def test_chapter_is_unique_per_outline_node(db_session) -> None:
    project = Project(title="写作项目")
    db_session.add(project)
    db_session.flush()
    node = OutlineNode(project_id=project.id, kind="chapter", title="第一章")
    db_session.add(node)
    db_session.flush()

    db_session.add(Chapter(project_id=project.id, outline_node_id=node.id, title="第一章"))
    db_session.commit()
    db_session.add(Chapter(project_id=project.id, outline_node_id=node.id, title="重复章节"))
    try:
        db_session.commit()
        raise AssertionError("应触发唯一约束")
    except IntegrityError:
        db_session.rollback()


def test_writing_patch_has_source_and_run_id(db_session) -> None:
    project = Project(title="补丁项目")
    db_session.add(project)
    db_session.flush()
    patch = ProposedPatch(
        project_id=project.id,
        session_id=None,
        message_id=None,
        source="writing",
        run_id=None,
        summary="写作补丁",
    )
    db_session.add(patch)
    db_session.commit()
    assert patch.source == "writing"
