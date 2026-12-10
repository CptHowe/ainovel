import time


def create_source(client, title: str = "分析语料") -> str:
    project_id = client.post("/api/projects", json={"title": "任务项目"}).json()["id"]
    content = (
        "沈砚推门，风雪灌进来。\n"
        "“把刀放下。”他说。\n"
        "来客没有动，只是把双手放在桌面上。\n"
    ) * 300
    response = client.post(
        f"/api/projects/{project_id}/style/sources",
        json={
            "title": title,
            "source_type": "upload",
            "content": content,
            "license_note": "作者本人授权",
            "rights_confirmed": True,
        },
    )
    assert response.status_code == 201
    return response.json()["id"]


def test_analyze_job_creates_asset(style_client) -> None:
    source_id = create_source(style_client)
    response = style_client.post(f"/api/style/sources/{source_id}/analyze")
    assert response.status_code == 202
    job_id = response.json()["id"]
    deadline = time.time() + 10
    job = None
    while time.time() < deadline:
        job = style_client.get(f"/api/style/jobs/{job_id}").json()
        if job["status"] in {"succeeded", "failed"}:
            break
        time.sleep(0.1)
    assert job is not None and job["status"] == "succeeded"
    assert job["progress"] == 100
    assert job["result_json"]["asset_id"]
    assert any(
        step["stage"] == "analyze" and step["status"] == "succeeded"
        for step in job["steps"]
    )
    source = style_client.get(f"/api/style/sources/{source_id}").json()
    assert source["status"] == "ready"


def test_style_sse_snapshot(style_client) -> None:
    source_id = create_source(style_client, "流式语料")
    job = style_client.post(f"/api/style/sources/{source_id}/analyze").json()
    time.sleep(0.5)
    with style_client.stream("GET", f"/api/style/jobs/{job['id']}/events") as response:
        assert response.status_code == 200
        body = "".join(response.iter_text())
    assert "snapshot" in body
    assert "done" in body
