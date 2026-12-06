def create_project(client, title: str = "事件项目") -> str:
    return client.post("/api/projects", json={"title": title}).json()["id"]


def create_entity(client, project_id: str, entity_type: str, name: str) -> dict:
    return client.post(
        f"/api/projects/{project_id}/entities",
        json={"type": entity_type, "name": name},
    ).json()


def test_event_time_and_unknown_lane(client) -> None:
    project_id = create_project(client)
    url = f"/api/projects/{project_id}/events"

    created = client.post(
        url,
        json={
            "title": "边城之夜",
            "time_label": "开元三年春",
            "time_precision": "year",
            "time_sort_start": 3.1,
            "time_sort_end": 3.2,
        },
    )
    assert created.status_code == 201
    assert created.json()["narrative_order"] == 1.0

    second = client.post(url, json={"title": "第二年", "time_precision": "year", "time_sort_start": 4})
    assert second.json()["narrative_order"] == 2.0

    unknown = client.post(
        url,
        json={"title": "很久以前", "time_precision": "unknown", "time_sort_start": 99},
    )
    assert unknown.status_code == 201
    assert unknown.json()["time_sort_start"] is None

    invalid = client.post(
        url,
        json={"title": "逆序", "time_precision": "year", "time_sort_start": 5, "time_sort_end": 2},
    )
    assert invalid.status_code == 422
    assert invalid.json()["detail"]["code"] == "invalid_time_range"

    missing = client.post(url, json={"title": "无排序", "time_precision": "year"})
    assert missing.status_code == 422
    assert missing.json()["detail"]["code"] == "missing_time_sort"


def test_event_location_and_participants_are_type_checked(client) -> None:
    project_id = create_project(client)
    character = create_entity(client, project_id, "character", "沈砚")
    location = create_entity(client, project_id, "location", "边城")
    item = create_entity(client, project_id, "item", "断刀")
    url = f"/api/projects/{project_id}/events"

    bad_location = client.post(
        url,
        json={
            "title": "错误地点",
            "time_precision": "year",
            "time_sort_start": 1,
            "location_id": character["id"],
        },
    )
    assert bad_location.status_code == 422
    assert bad_location.json()["detail"]["code"] == "invalid_location_type"

    bad_participant = client.post(
        url,
        json={
            "title": "错误参与者",
            "time_precision": "year",
            "time_sort_start": 1,
            "participants": [{"entity_id": item["id"], "role": "participant"}],
        },
    )
    assert bad_participant.status_code == 422
    assert bad_participant.json()["detail"]["code"] == "invalid_participant_type"

    ok = client.post(
        url,
        json={
            "title": "雪夜出城",
            "time_precision": "day",
            "time_sort_start": 1,
            "location_id": location["id"],
            "participants": [{"entity_id": character["id"], "role": "protagonist", "note": "独自"}],
        },
    )
    assert ok.status_code == 201
    assert ok.json()["location_id"] == location["id"]
    assert ok.json()["participants"][0]["role"] == "protagonist"

    assert client.delete(f"/api/projects/{project_id}").status_code == 204
    assert client.get(f"/api/projects/{project_id}").status_code == 404


def test_event_outline_node_must_belong_to_same_project(client) -> None:
    project_id = create_project(client)
    other_project = create_project(client, "另一个项目")
    other_node = client.post(
        f"/api/projects/{other_project}/outline",
        json={"title": "外部卷", "kind": "volume"},
    ).json()
    node = client.post(
        f"/api/projects/{project_id}/outline",
        json={"title": "第一卷", "kind": "volume"},
    ).json()
    url = f"/api/projects/{project_id}/events"

    cross = client.post(
        url,
        json={
            "title": "错误归属",
            "time_precision": "year",
            "time_sort_start": 1,
            "outline_node_id": other_node["id"],
        },
    )
    assert cross.status_code == 422
    assert cross.json()["detail"]["code"] == "invalid_outline_node"

    ok = client.post(
        url,
        json={
            "title": "正确归属",
            "time_precision": "year",
            "time_sort_start": 1,
            "outline_node_id": node["id"],
        },
    )
    assert ok.status_code == 201
    assert ok.json()["outline_node_id"] == node["id"]

    assert client.delete(f"/api/projects/{project_id}").status_code == 204
    assert client.get(f"/api/projects/{project_id}").status_code == 404
