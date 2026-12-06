def setup_project(client) -> dict:
    project_id = client.post("/api/projects", json={"title": "图谱项目"}).json()["id"]
    character = client.post(
        f"/api/projects/{project_id}/entities",
        json={"type": "character", "name": "沈砚"},
    ).json()
    faction = client.post(
        f"/api/projects/{project_id}/entities",
        json={"type": "faction", "name": "北境军"},
    ).json()
    border = client.post(
        f"/api/projects/{project_id}/entities",
        json={"type": "location", "name": "边城", "attributes_json": {"region": "北境"}},
    ).json()
    snow = client.post(
        f"/api/projects/{project_id}/entities",
        json={"type": "location", "name": "雪原", "attributes_json": {"region": "北境"}},
    ).json()
    client.post(
        f"/api/projects/{project_id}/relations",
        json={"source_id": character["id"], "target_id": faction["id"], "type": "member_of"},
    )
    route = client.post(
        f"/api/projects/{project_id}/relations",
        json={"source_id": border["id"], "target_id": snow["id"], "type": "route"},
    ).json()

    volume = client.post(
        f"/api/projects/{project_id}/outline",
        json={"title": "第一卷", "kind": "volume"},
    ).json()
    chapter = client.post(
        f"/api/projects/{project_id}/outline",
        json={"title": "第一章", "kind": "chapter", "parent_id": volume["id"]},
    ).json()

    first = client.post(
        f"/api/projects/{project_id}/events",
        json={
            "title": "开篇",
            "time_precision": "year",
            "time_sort_start": 1,
            "time_label": "元年",
            "location_id": border["id"],
            "outline_node_id": chapter["id"],
            "narrative_order": 2,
            "participants": [{"entity_id": character["id"], "role": "protagonist"}],
        },
    ).json()
    second = client.post(
        f"/api/projects/{project_id}/events",
        json={
            "title": "中段",
            "time_precision": "year",
            "time_sort_start": 2,
            "outline_node_id": volume["id"],
            "narrative_order": 1,
        },
    ).json()
    unknown = client.post(
        f"/api/projects/{project_id}/events",
        json={"title": "未知", "time_precision": "unknown"},
    ).json()

    return {
        "project_id": project_id,
        "character": character,
        "faction": faction,
        "border": border,
        "snow": snow,
        "route": route,
        "volume": volume,
        "chapter": chapter,
        "first": first,
        "second": second,
        "unknown": unknown,
    }


def test_timeline_story_and_narrative_sort(client) -> None:
    data = setup_project(client)
    project_id = data["project_id"]

    story = client.get(f"/api/projects/{project_id}/graph?view=timeline").json()
    assert [node["label"] for node in story["nodes"]] == ["开篇", "中段", "未知"]
    assert len(story["edges"]) == 1
    assert story["edges"][0]["source"] == data["first"]["id"]
    assert story["edges"][0]["target"] == data["second"]["id"]
    unknown_node = next(node for node in story["nodes"] if node["label"] == "未知")
    assert unknown_node["y"] == 320

    narrative = client.get(
        f"/api/projects/{project_id}/graph?view=timeline&sort=narrative"
    ).json()
    assert [node["label"] for node in narrative["nodes"]] == ["中段", "开篇", "未知"]


def test_world_view_excludes_locations(client) -> None:
    data = setup_project(client)
    world = client.get(
        f"/api/projects/{data['project_id']}/graph?view=world"
    ).json()
    labels = [node["label"] for node in world["nodes"]]
    assert "边城" not in labels
    assert "沈砚" in labels
    assert any(edge["type"] == "member_of" for edge in world["edges"])


def test_map_view_uses_route_edges(client) -> None:
    data = setup_project(client)
    map_data = client.get(
        f"/api/projects/{data['project_id']}/graph?view=map"
    ).json()
    assert sorted(node["label"] for node in map_data["nodes"]) == ["边城", "雪原"]
    assert [edge["id"] for edge in map_data["edges"]] == [data["route"]["id"]]
    assert all(node["data"]["region"] == "北境" for node in map_data["nodes"])


def test_timeline_character_filter(client) -> None:
    data = setup_project(client)
    filtered = client.get(
        f"/api/projects/{data['project_id']}/graph?view=timeline&character_id={data['character']['id']}"
    ).json()
    assert [node["label"] for node in filtered["nodes"]] == ["开篇"]


def test_timeline_volume_filter_includes_descendant_chapters(client) -> None:
    data = setup_project(client)
    project_id = data["project_id"]

    filtered = client.get(
        f"/api/projects/{project_id}/graph?view=timeline&volume_id={data['volume']['id']}"
    ).json()
    assert [node["label"] for node in filtered["nodes"]] == ["开篇", "中段"]

    missing = client.get(
        f"/api/projects/{project_id}/graph?view=timeline&volume_id=missing-volume"
    )
    assert missing.status_code == 422
    assert missing.json()["detail"]["code"] == "invalid_volume"


def test_layout_is_saved_and_applied(client) -> None:
    data = setup_project(client)
    project_id = data["project_id"]
    event_id = data["first"]["id"]

    saved = client.put(
        f"/api/projects/{project_id}/graph/layout",
        json={"view": "timeline", "items": [{"node_id": event_id, "x": 999, "y": 888}]},
    )
    assert saved.status_code == 200
    assert saved.json()["saved"] == 1

    graph = client.get(f"/api/projects/{project_id}/graph?view=timeline").json()
    node = next(item for item in graph["nodes"] if item["id"] == event_id)
    assert node["x"] == 999
    assert node["y"] == 888
    assert graph["meta"]["layout_saved"] is True
