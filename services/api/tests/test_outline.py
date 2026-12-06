def create_project(client, title: str = "大纲项目") -> str:
    return client.post("/api/projects", json={"title": title}).json()["id"]


def create_node(client, project_id: str, title: str, parent_id: str | None = None, kind: str = "act") -> dict:
    response = client.post(
        f"/api/projects/{project_id}/outline",
        json={"title": title, "kind": kind, "parent_id": parent_id},
    )
    assert response.status_code == 201
    return response.json()


def test_outline_parent_same_project_and_default_order(client) -> None:
    project_id = create_project(client)
    other_project = create_project(client, "另一个项目")
    other_node = create_node(client, other_project, "外部节点")

    root = create_node(client, project_id, "第一幕")
    child = create_node(client, project_id, "第一卷", root["id"], "volume")
    assert child["order_index"] == 1.0

    invalid_parent = client.post(
        f"/api/projects/{project_id}/outline",
        json={"title": "错误父节点", "kind": "chapter", "parent_id": other_node["id"]},
    )
    assert invalid_parent.status_code == 422
    assert invalid_parent.json()["detail"]["code"] == "invalid_outline_parent"


def test_outline_cycle_is_rejected(client) -> None:
    project_id = create_project(client)
    act = create_node(client, project_id, "第一幕")
    volume = create_node(client, project_id, "第一卷", act["id"], "volume")
    chapter = create_node(client, project_id, "第一章", volume["id"], "chapter")

    cycle = client.patch(
        f"/api/projects/{project_id}/outline/{act['id']}",
        json={"version": 1, "parent_id": chapter["id"]},
    )
    assert cycle.status_code == 409
    assert cycle.json()["detail"]["code"] == "outline_cycle"


def test_outline_delete_rejects_children(client) -> None:
    project_id = create_project(client)
    act = create_node(client, project_id, "第一幕")
    create_node(client, project_id, "第一卷", act["id"], "volume")

    blocked = client.delete(f"/api/projects/{project_id}/outline/{act['id']}")
    assert blocked.status_code == 409
    assert blocked.json()["detail"]["code"] == "outline_has_children"
