import time


def make_asset(client) -> str:
    project_id = client.post("/api/projects", json={"title": "资产项目"}).json()["id"]
    content = "沈砚推门，风雪灌进来。\n“把刀放下。”他说。\n" * 300
    source = client.post(
        f"/api/projects/{project_id}/style/sources",
        json={
            "title": "资产语料",
            "source_type": "upload",
            "content": content,
            "license_note": "作者本人授权",
            "rights_confirmed": True,
        },
    ).json()
    job = client.post(f"/api/style/sources/{source['id']}/analyze").json()
    for _ in range(100):
        current = client.get(f"/api/style/jobs/{job['id']}").json()
        if current["status"] == "succeeded":
            return current["result_json"]["asset_id"]
        time.sleep(0.1)
    raise AssertionError("分析未完成")


def test_list_and_get_asset(style_client) -> None:
    asset_id = make_asset(style_client)
    project_id = style_client.get(f"/api/style/assets/{asset_id}").json()["project_id"]
    assets = style_client.get(f"/api/projects/{project_id}/style/assets").json()
    assert any(item["id"] == asset_id for item in assets)
    detail = style_client.get(f"/api/style/assets/{asset_id}").json()
    assert detail["version"]["style_guide_json"]["name"]


def test_edit_asset_creates_version(style_client) -> None:
    asset_id = make_asset(style_client)
    detail = style_client.get(f"/api/style/assets/{asset_id}").json()
    version = detail["version"]["version"]
    response = style_client.patch(
        f"/api/style/assets/{asset_id}",
        json={"base_version": version, "name": "修订资产", "narrative_rules": ["新规则"]},
    )
    assert response.status_code == 200
    updated = style_client.get(f"/api/style/assets/{asset_id}").json()
    assert updated["version"]["version"] == version + 1
    assert updated["version"]["style_guide_json"]["narrative_rules"] == ["新规则"]


def test_import_style_guide(style_client) -> None:
    project_id = style_client.post("/api/projects", json={"title": "导入项目"}).json()["id"]
    response = style_client.post(
        f"/api/projects/{project_id}/style/assets/import",
        json={
            "name": "外部风格",
            "style_guide": {
                "name": "外部风格",
                "source": "manual",
                "summary": "冷峻",
                "narrative_rules": ["动作先行"],
                "banned_phrases": [],
                "dialogue_ratio": [0.2, 0.6],
                "sentence_length": [10, 35],
            },
        },
    )
    assert response.status_code == 201
    assert response.json()["kind"] == "imported"
