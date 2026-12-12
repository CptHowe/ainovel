import time

from app.models import (
    Chapter,
    ChapterVersion,
    GenerationRun,
    OutlineNode,
    PatchItem,
    Project,
    ProposedPatch,
)
from app.routers.runs import _terminal_events


def create_chapter(client, title: str = "第一章") -> tuple[str, str]:
    project_id = client.post("/api/projects", json={"title": "运行项目"}).json()["id"]
    node = client.post(
        f"/api/projects/{project_id}/outline",
        json={"title": title, "kind": "chapter"},
    ).json()
    chapter = client.post(
        f"/api/projects/{project_id}/chapters",
        json={"outline_node_id": node["id"]},
    ).json()
    return project_id, chapter["id"]


def test_run_completes_and_exposes_steps(writing_client) -> None:
    _, chapter_id = create_chapter(writing_client)
    response = writing_client.post(
        f"/api/chapters/{chapter_id}/runs",
        json={"instructions": "加强氛围", "target_words": 3000, "max_revision_rounds": 0},
    )
    assert response.status_code == 202
    run_id = response.json()["id"]

    deadline = time.time() + 10
    run = None
    while time.time() < deadline:
        run = writing_client.get(f"/api/runs/{run_id}").json()
        if run["status"] in {"succeeded", "failed", "cancelled", "interrupted"}:
            break
        time.sleep(0.1)
    assert run is not None
    assert run["status"] == "succeeded"
    assert run["progress"] == 100
    assert len(run["steps"]) >= 5


def test_active_run_conflict(writing_client) -> None:
    _, chapter_id = create_chapter(writing_client, "冲突章")
    first = writing_client.post(f"/api/chapters/{chapter_id}/runs", json={})
    assert first.status_code == 202
    second = writing_client.post(f"/api/chapters/{chapter_id}/runs", json={})
    assert second.status_code == 409
    assert second.json()["detail"]["code"] == "run_in_progress"


def test_sse_snapshot_and_done(writing_client) -> None:
    _, chapter_id = create_chapter(writing_client, "流式章")
    run = writing_client.post(f"/api/chapters/{chapter_id}/runs", json={}).json()
    time.sleep(0.5)
    with writing_client.stream("GET", f"/api/runs/{run['id']}/events") as response:
        assert response.status_code == 200
        body = "".join(response.iter_text())
    assert "snapshot" in body
    assert "done" in body
    assert "artifact_ready" in body


def test_terminal_events_include_artifact_and_patch(db_session) -> None:
    project = Project(title="事件项目")
    db_session.add(project)
    db_session.flush()
    node = OutlineNode(project_id=project.id, kind="chapter", title="第一章")
    db_session.add(node)
    db_session.flush()
    chapter = Chapter(project_id=project.id, outline_node_id=node.id, title="第一章")
    db_session.add(chapter)
    db_session.flush()
    run = GenerationRun(project_id=project.id, chapter_id=chapter.id, status="succeeded")
    db_session.add(run)
    db_session.flush()
    version = ChapterVersion(
        chapter_id=chapter.id,
        version=1,
        content="正文",
        word_count=2,
        plan_json={},
        review_json={},
        metrics_json={},
        status="draft",
        run_id=run.id,
    )
    patch = ProposedPatch(
        project_id=project.id,
        source="writing",
        run_id=run.id,
        summary="写作补丁",
    )
    db_session.add_all([version, patch])
    db_session.flush()
    db_session.add(
        PatchItem(
            patch_id=patch.id,
            op="create",
            kind="entity",
            payload_json={"name": "沈砚"},
        )
    )
    db_session.commit()

    events = dict(_terminal_events(db_session, run))
    assert events["artifact_ready"]["version_id"] == version.id
    assert events["artifact_ready"]["word_count"] == 2
    assert events["patch_created"]["patch_id"] == patch.id
    assert events["patch_created"]["item_count"] == 1
