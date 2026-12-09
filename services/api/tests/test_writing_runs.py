import time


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
