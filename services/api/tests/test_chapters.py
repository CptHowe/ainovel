def create_project(client, title: str = "写作项目") -> str:
    return client.post("/api/projects", json={"title": title}).json()["id"]


def create_outline_chapter(client, project_id: str) -> dict:
    act = client.post(
        f"/api/projects/{project_id}/outline",
        json={"title": "第一幕", "kind": "act"},
    ).json()
    volume = client.post(
        f"/api/projects/{project_id}/outline",
        json={"title": "第一卷", "kind": "volume", "parent_id": act["id"]},
    ).json()
    response = client.post(
        f"/api/projects/{project_id}/outline",
        json={"title": "第一章 雪夜", "kind": "chapter", "parent_id": volume["id"]},
    )
    assert response.status_code == 201
    return response.json()


def test_create_chapter_from_outline(client) -> None:
    project_id = create_project(client)
    node = create_outline_chapter(client, project_id)
    response = client.post(
        f"/api/projects/{project_id}/chapters",
        json={"outline_node_id": node["id"], "target_words": 3000},
    )
    assert response.status_code == 201
    body = response.json()
    assert body["title"] == "第一章 雪夜"
    assert body["status"] == "planned"

    again = client.post(
        f"/api/projects/{project_id}/chapters",
        json={"outline_node_id": node["id"]},
    )
    assert again.status_code == 409
    assert again.json()["detail"]["code"] == "chapter_exists"


def test_save_plan_and_detail(client) -> None:
    project_id = create_project(client)
    node = create_outline_chapter(client, project_id)
    chapter = client.post(
        f"/api/projects/{project_id}/chapters",
        json={"outline_node_id": node["id"]},
    ).json()
    character = client.post(
        f"/api/projects/{project_id}/entities",
        json={"type": "character", "name": "沈砚"},
    ).json()

    response = client.put(
        f"/api/chapters/{chapter['id']}/plan",
        json={
            "scenes": [
                {
                    "title": "客栈试探",
                    "goal": "确认来客身份",
                    "conflict": "不能暴露旧身份",
                    "turn": "旧刀出现",
                    "pov_entity_id": character["id"],
                    "pov_name": "沈砚",
                    "location_name": "边城客栈",
                    "beats": ["雪夜投宿", "旧刀出鞘"],
                    "estimated_words": 900,
                }
            ]
        },
    )
    assert response.status_code == 200
    detail = client.get(f"/api/chapters/{chapter['id']}").json()
    assert len(detail["scenes"]) == 1
    assert detail["scenes"][0]["pov_name"] == "沈砚"
    assert detail["chapter"]["status"] == "drafting"


def test_outline_delete_blocked_by_chapter(client) -> None:
    project_id = create_project(client)
    node = create_outline_chapter(client, project_id)
    client.post(
        f"/api/projects/{project_id}/chapters",
        json={"outline_node_id": node["id"]},
    )
    blocked = client.delete(f"/api/projects/{project_id}/outline/{node['id']}")
    assert blocked.status_code == 409
    assert blocked.json()["detail"]["code"] == "outline_has_chapter"


def test_entity_referenced_by_scene_cannot_be_deleted(client) -> None:
    project_id = create_project(client)
    node = create_outline_chapter(client, project_id)
    chapter = client.post(
        f"/api/projects/{project_id}/chapters",
        json={"outline_node_id": node["id"]},
    ).json()
    character = client.post(
        f"/api/projects/{project_id}/entities",
        json={"type": "character", "name": "沈砚"},
    ).json()
    client.put(
        f"/api/chapters/{chapter['id']}/plan",
        json={
            "scenes": [
                {
                    "title": "试探",
                    "pov_entity_id": character["id"],
                    "pov_name": "沈砚",
                    "beats": [],
                }
            ]
        },
    )
    blocked = client.delete(f"/api/projects/{project_id}/entities/{character['id']}")
    assert blocked.status_code == 409
    assert blocked.json()["detail"]["code"] == "entity_referenced"
