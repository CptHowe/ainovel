def create_project(client, title: str) -> str:
    return client.post("/api/projects", json={"title": title}).json()["id"]


def create_entity(client, project_id: str, entity_type: str, name: str) -> dict:
    response = client.post(
        f"/api/projects/{project_id}/entities",
        json={"type": entity_type, "name": name},
    )
    assert response.status_code == 201
    return response.json()


def test_relation_rejects_cross_project_and_self(client) -> None:
    p1 = create_project(client, "项目一")
    p2 = create_project(client, "项目二")
    a = create_entity(client, p1, "character", "甲")
    b = create_entity(client, p2, "character", "乙")

    cross = client.post(
        f"/api/projects/{p1}/relations",
        json={"source_id": a["id"], "target_id": b["id"], "type": "knows"},
    )
    assert cross.status_code == 422
    assert cross.json()["detail"]["code"] == "invalid_reference"

    self_loop = client.post(
        f"/api/projects/{p1}/relations",
        json={"source_id": a["id"], "target_id": a["id"], "type": "knows"},
    )
    assert self_loop.status_code == 422
    assert self_loop.json()["detail"]["code"] == "self_relation"


def test_route_relation_requires_locations(client) -> None:
    project_id = create_project(client, "路线项目")
    character = create_entity(client, project_id, "character", "甲")
    location = create_entity(client, project_id, "location", "边城")

    invalid = client.post(
        f"/api/projects/{project_id}/relations",
        json={"source_id": character["id"], "target_id": location["id"], "type": "route"},
    )
    assert invalid.status_code == 422
    assert invalid.json()["detail"]["code"] == "invalid_route"

    other_location = create_entity(client, project_id, "location", "雪原")
    valid = client.post(
        f"/api/projects/{project_id}/relations",
        json={
            "source_id": location["id"],
            "target_id": other_location["id"],
            "type": "route",
            "attributes_json": {"distance_km": 120, "terrain": "山路"},
            "directed": True,
        },
    )
    assert valid.status_code == 201
    assert valid.json()["attributes_json"]["distance_km"] == 120
    assert valid.json()["directed"] is True


def test_relation_strength_range(client) -> None:
    project_id = create_project(client, "强度项目")
    a = create_entity(client, project_id, "character", "甲")
    b = create_entity(client, project_id, "character", "乙")
    response = client.post(
        f"/api/projects/{project_id}/relations",
        json={"source_id": a["id"], "target_id": b["id"], "type": "ally", "strength": 6},
    )
    assert response.status_code == 422
