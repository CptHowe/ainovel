from app.models import Chapter, OutlineNode, Project
from app.writing.context import build_context
from app.writing.schemas import StyleGuide


def test_context_contains_style_guide(db_session) -> None:
    project = Project(title="风格项目", tone="冷峻")
    db_session.add(project)
    db_session.flush()
    node = OutlineNode(project_id=project.id, kind="chapter", title="第一章")
    db_session.add(node)
    db_session.flush()
    chapter = Chapter(project_id=project.id, outline_node_id=node.id, title="第一章")
    db_session.add(chapter)
    db_session.commit()

    guide = StyleGuide(
        name="冷峻",
        summary="短句为主，动作先行。",
        narrative_rules=["每个场景至少一个感官细节"],
        style_examples=["甲推门，风雪灌进来。"],
        lexicon=["雪粒"],
        anti_patterns=["少用解释性独白"],
    )
    pack = build_context(db_session, project, chapter, [], "加强氛围", 6000, guide=guide)
    assert "短句为主" in pack.text
    assert "每个场景至少一个感官细节" in pack.text
    assert "甲推门" in pack.text
    assert "少用解释性独白" in pack.text
