def create_project(client, title: str = "测试项目") -> str:
    response = client.post("/api/projects", json={"title": title})
    assert response.status_code == 201
    return response.json()["id"]


def test_entity_unique_name_and_attributes(client) -> None:
    project_id = create_project(client)
    url = f"/api/projects/{project_id}/entities"

    created = client.post(
        url,
        json={
            "type": "character",
            "name": "沈砚",
            "aliases_json": ["阿砚"],
            "summary": "边城刀客",
            "attributes_json": {"gender": "男", "unknown_field": "保留"},
        },
    )
    assert created.status_code == 201
    entity = created.json()
    assert entity["version"] == 1
    assert entity["attributes_json"]["gender"] == "男"
    assert entity["attributes_json"]["extra"] == {"unknown_field": "保留"}

    duplicate = client.post(url, json={"type": "character", "name": "沈砚"})
    assert duplicate.status_code == 409
    assert duplicate.json()["detail"]["code"] == "duplicate_entity"

    other_type = client.post(url, json={"type": "location", "name": "沈砚"})
    assert other_type.status_code == 201


def test_entity_update_uses_optimistic_lock(client) -> None:
    project_id = create_project(client)
    url = f"/api/projects/{project_id}/entities"
    entity = client.post(url, json={"type": "character", "name": "顾青"}).json()

    ok = client.patch(f"{url}/{entity['id']}", json={"version": 1, "summary": "剑客"})
    assert ok.status_code == 200
    assert ok.json()["version"] == 2
    assert ok.json()["summary"] == "剑客"

    conflict = client.patch(f"{url}/{entity['id']}", json={"version": 1, "summary": "旧版本"})
    assert conflict.status_code == 409
    assert conflict.json()["detail"]["code"] == "version_conflict"
    assert conflict.json()["detail"]["current_version"] == 2


def test_delete_referenced_entity_is_rejected(client) -> None:
    project_id = create_project(client)
    url = f"/api/projects/{project_id}/entities"
    character = client.post(url, json={"type": "character", "name": "沈砚"}).json()
    location = client.post(url, json={"type": "location", "name": "边城"}).json()

    relation = client.post(
        f"/api/projects/{project_id}/relations",
        json={
            "source_id": character["id"],
            "target_id": location["id"],
            "type": "knows",
            "strength": 3,
        },
    )
    assert relation.status_code == 201

    blocked = client.delete(f"{url}/{character['id']}")
    assert blocked.status_code == 409
    detail = blocked.json()["detail"]
    assert detail["code"] == "entity_referenced"
    assert detail["references"]["relations"] == [relation.json()["id"]]

    assert client.delete(f"/api/projects/{project_id}/relations/{relation.json()['id']}").status_code == 204
    assert client.delete(f"{url}/{character['id']}").status_code == 204
