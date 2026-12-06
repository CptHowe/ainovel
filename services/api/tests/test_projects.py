def test_project_crud(client) -> None:
    created = client.post(
        "/api/projects",
        json={"title": "长夜", "genre": "玄幻", "target_words": 300000, "synopsis": "一句话简介"},
    )
    assert created.status_code == 201
    project = created.json()
    project_id = project["id"]
    assert project["title"] == "长夜"
    assert project["genre"] == "玄幻"
    assert project["target_words"] == 300000

    listed = client.get("/api/projects")
    assert listed.status_code == 200
    assert [item["id"] for item in listed.json()] == [project_id]

    detail = client.get(f"/api/projects/{project_id}")
    assert detail.status_code == 200
    assert detail.json()["synopsis"] == "一句话简介"

    patched = client.patch(f"/api/projects/{project_id}", json={"title": "长夜将明"})
    assert patched.status_code == 200
    assert patched.json()["title"] == "长夜将明"
    assert patched.json()["genre"] == "玄幻"

    deleted = client.delete(f"/api/projects/{project_id}")
    assert deleted.status_code == 204
    assert client.get(f"/api/projects/{project_id}").status_code == 404


def test_project_requires_title(client) -> None:
    response = client.post("/api/projects", json={"title": ""})
    assert response.status_code == 422


def test_missing_project_returns_404(client) -> None:
    response = client.get("/api/projects/does-not-exist")
    assert response.status_code == 404
    assert response.json()["detail"]["code"] == "project_not_found"
