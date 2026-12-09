import time
from pathlib import Path


def make_version(client) -> tuple[str, str]:
    project_id = client.post("/api/projects", json={"title": "定稿项目"}).json()["id"]
    node = client.post(
        f"/api/projects/{project_id}/outline", json={"title": "第一章", "kind": "chapter"}
    ).json()
    chapter = client.post(
        f"/api/projects/{project_id}/chapters", json={"outline_node_id": node["id"]}
    ).json()
    client.post(f"/api/chapters/{chapter['id']}/runs", json={})
    for _ in range(200):
        detail = client.get(f"/api/chapters/{chapter['id']}").json()
        if detail["versions"]:
            return chapter["id"], detail["versions"][0]["id"]
        time.sleep(0.05)
    raise AssertionError("未生成版本")


def test_edit_and_approve_version(writing_client) -> None:
    chapter_id, version_id = make_version(writing_client)
    edited = writing_client.patch(
        f"/api/versions/{version_id}", json={"content": "沈砚推门。风雪灌进来。" * 100}
    )
    assert edited.status_code == 200
    assert edited.json()["word_count"] > 0

    approved = writing_client.post(
        f"/api/versions/{version_id}/approve", json={"acknowledge_warnings": True}
    )
    assert approved.status_code == 200
    assert approved.json()["version"]["status"] == "approved"
    detail = writing_client.get(f"/api/chapters/{chapter_id}").json()
    assert detail["chapter"]["status"] == "approved"
    assert detail["chapter"]["approved_version_id"] == version_id


def test_export_contains_approved_chapter(writing_client) -> None:
    chapter_id, version_id = make_version(writing_client)
    writing_client.post(
        f"/api/versions/{version_id}/approve", json={"acknowledge_warnings": True}
    )
    project_id = writing_client.get(f"/api/chapters/{chapter_id}").json()["chapter"]["project_id"]
    response = writing_client.post(
        f"/api/projects/{project_id}/export", json={"format": "markdown"}
    )
    assert response.status_code == 200
    text = Path(response.json()["path"]).read_text(encoding="utf-8")
    assert "## 正文" in text
