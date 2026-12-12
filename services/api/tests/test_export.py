import json
import os
import time
from pathlib import Path
from urllib.parse import unquote

from app.config import get_settings
from app.services.export_service import cleanup_exports


def prepare_project(client) -> str:
    project = client.post(
        "/api/projects",
        json={
            "title": "长夜",
            "genre": "玄幻",
            "theme": "秩序与自由",
            "tone": "冷峻",
            "pov": "第三人称",
            "synopsis": "边城刀客",
        },
    ).json()
    project_id = project["id"]
    client.post(
        f"/api/projects/{project_id}/entities",
        json={"type": "character", "name": "沈砚", "summary": "刀客"},
    )
    client.post(
        f"/api/projects/{project_id}/events",
        json={"title": "雪夜出城", "time_precision": "year", "time_sort_start": 1},
    )
    client.post(
        f"/api/projects/{project_id}/outline",
        json={"title": "第一幕", "kind": "act"},
    )
    return project_id


def test_export_markdown_and_json(client, tmp_path, monkeypatch) -> None:
    monkeypatch.setattr(get_settings(), "exports_dir", str(tmp_path))
    project_id = prepare_project(client)

    markdown = client.post(
        f"/api/projects/{project_id}/export", json={"format": "markdown"}
    )
    assert markdown.status_code == 200
    markdown_body = markdown.json()
    markdown_path = Path(markdown_body["path"])
    assert markdown_path.exists()
    assert markdown_path.parent == tmp_path
    text = markdown_path.read_text(encoding="utf-8")
    assert "# 长夜" in text
    assert "沈砚" in text
    assert "## 事件时间线" in text
    assert "第一幕" in text

    download = client.get(
        f"/api/projects/{project_id}/export/download/{markdown_path.name}"
    )
    assert download.status_code == 200
    assert "# 长夜" in download.text
    assert markdown_path.name in unquote(download.headers["content-disposition"])

    missing = client.get(
        f"/api/projects/{project_id}/export/download/missing.md"
    )
    assert missing.status_code == 404

    exported = client.post(
        f"/api/projects/{project_id}/export", json={"format": "json"}
    )
    assert exported.status_code == 200
    json_path = Path(exported.json()["path"])
    payload = json.loads(json_path.read_text(encoding="utf-8"))
    assert payload["project"]["title"] == "长夜"
    assert payload["entities"][0]["name"] == "沈砚"
    assert payload["events"][0]["title"] == "雪夜出城"


def test_export_sanitizes_path(client, tmp_path, monkeypatch) -> None:
    monkeypatch.setattr(get_settings(), "exports_dir", str(tmp_path))
    project = client.post(
        "/api/projects", json={"title": "../../etc/passwd"}
    ).json()
    response = client.post(
        f"/api/projects/{project['id']}/export", json={"format": "markdown"}
    )
    path = Path(response.json()["path"])
    assert path.parent == tmp_path
    assert ".." not in path.name
    assert "/" not in path.name


def test_list_and_delete_export_files(client, tmp_path, monkeypatch) -> None:
    monkeypatch.setattr(get_settings(), "exports_dir", str(tmp_path))
    project_id = prepare_project(client)
    created = client.post(
        f"/api/projects/{project_id}/export", json={"format": "markdown"}
    ).json()
    name = Path(created["path"]).name

    files = client.get(f"/api/projects/{project_id}/export/files")
    assert files.status_code == 200
    listing = files.json()
    assert [item["name"] for item in listing] == [name]
    assert listing[0]["bytes"] > 0

    deleted = client.delete(f"/api/projects/{project_id}/export/files/{name}")
    assert deleted.status_code == 204
    assert not (tmp_path / name).exists()
    missing = client.delete(f"/api/projects/{project_id}/export/files/{name}")
    assert missing.status_code == 404


def test_export_retention_keeps_latest(client, tmp_path, monkeypatch) -> None:
    monkeypatch.setattr(get_settings(), "exports_dir", str(tmp_path))
    monkeypatch.setattr(get_settings(), "export_keep_count", 1)
    monkeypatch.setattr(get_settings(), "export_retention_days", 0)
    project_id = prepare_project(client)
    client.post(f"/api/projects/{project_id}/export", json={"format": "markdown"})
    second = client.post(
        f"/api/projects/{project_id}/export", json={"format": "markdown"}
    ).json()
    files = list(tmp_path.glob("*.md"))
    assert [path.name for path in files] == [Path(second["path"]).name]


def test_cleanup_exports_by_age(tmp_path) -> None:
    old = tmp_path / "old.md"
    new = tmp_path / "new.md"
    old.write_text("old", encoding="utf-8")
    new.write_text("new", encoding="utf-8")
    old_time = time.time() - 40 * 86400
    os.utime(old, (old_time, old_time))

    removed = cleanup_exports(tmp_path, keep_count=10, retention_days=30)
    assert removed == [old]
    assert not old.exists()
    assert new.exists()
