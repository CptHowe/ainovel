from pathlib import Path


def create_project(client, title: str = "文风项目") -> str:
    return client.post("/api/projects", json={"title": title}).json()["id"]


def test_import_text_source(client) -> None:
    project_id = create_project(client)
    content = "雪落在檐角。\n沈砚推门，没有回头。\n" * 400
    response = client.post(
        f"/api/projects/{project_id}/style/sources",
        json={
            "title": "示例语料",
            "source_type": "upload",
            "content": content,
            "license_note": "作者本人授权",
            "rights_confirmed": True,
        },
    )
    assert response.status_code == 201
    body = response.json()
    assert body["char_count"] >= 5000
    assert body["status"] == "imported"

    detail = client.get(f"/api/style/sources/{body['id']}").json()
    assert detail["preview"].startswith("雪落在檐角")


def test_rights_confirmation_required(client) -> None:
    project_id = create_project(client)
    response = client.post(
        f"/api/projects/{project_id}/style/sources",
        json={
            "title": "无授权",
            "source_type": "upload",
            "content": "正文" * 3000,
            "license_note": "无",
            "rights_confirmed": False,
        },
    )
    assert response.status_code == 422


def test_duplicate_source_rejected(client) -> None:
    project_id = create_project(client)
    content = "重复语料。" * 1000
    payload = {
        "title": "重复",
        "source_type": "upload",
        "content": content,
        "license_note": "作者本人授权",
        "rights_confirmed": True,
    }
    first = client.post(f"/api/projects/{project_id}/style/sources", json=payload)
    assert first.status_code == 201
    second = client.post(f"/api/projects/{project_id}/style/sources", json=payload)
    assert second.status_code == 409
    assert second.json()["detail"]["code"] == "source_duplicate"


def test_delete_source_removes_file(client) -> None:
    from app.config import get_settings

    project_id = create_project(client)
    source = client.post(
        f"/api/projects/{project_id}/style/sources",
        json={
            "title": "待删除",
            "source_type": "upload",
            "content": "待删除语料。" * 1000,
            "license_note": "作者本人授权",
            "rights_confirmed": True,
        },
    ).json()
    file_path = Path(get_settings().corpus_dir) / project_id / f"{source['id']}.txt"
    assert file_path.exists()
    deleted = client.delete(f"/api/style/sources/{source['id']}")
    assert deleted.status_code == 204
    assert not file_path.exists()


def test_import_builtin_example(client) -> None:
    project_id = create_project(client)
    response = client.post(
        f"/api/projects/{project_id}/style/sources",
        json={
            "source_type": "builtin",
            "example_id": "demo-warm-dialogue",
            "rights_confirmed": True,
        },
    )
    assert response.status_code == 201
    body = response.json()
    assert body["title"] == "内置示例：温暖对白"
    assert body["char_count"] >= 5000
    assert body["status"] == "imported"
