def test_bible_aggregates_and_scores_completeness(client) -> None:
    project = client.post(
        "/api/projects",
        json={
            "title": "长夜",
            "genre": "玄幻",
            "theme": "秩序与自由",
            "tone": "冷峻",
            "pov": "第三人称",
            "synopsis": "边城刀客卷入王朝更替",
        },
    ).json()
    project_id = project["id"]

    client.post(
        f"/api/projects/{project_id}/entities",
        json={"type": "character", "name": "沈砚", "status": "confirmed"},
    )
    client.post(
        f"/api/projects/{project_id}/entities",
        json={"type": "location", "name": "边城"},
    )
    client.post(
        f"/api/projects/{project_id}/entities",
        json={"type": "faction", "name": "北境军"},
    )
    client.post(
        f"/api/projects/{project_id}/events",
        json={"title": "雪夜出城", "time_precision": "year", "time_sort_start": 1},
    )
    client.post(
        f"/api/projects/{project_id}/outline",
        json={"title": "第一幕", "kind": "act"},
    )

    response = client.get(f"/api/projects/{project_id}/bible")
    assert response.status_code == 200
    bible = response.json()

    assert bible["project"]["title"] == "长夜"
    assert len(bible["entities"]) == 3
    assert len(bible["relations"]) == 0
    assert len(bible["events"]) == 1
    assert len(bible["outline"]) == 1

    completeness = bible["completeness"]
    assert completeness["overall"] == 36
    sections = {section["key"]: section for section in completeness["sections"]}
    assert sections["meta"]["score"] == 1.0
    assert sections["characters"]["score"] == 0.3333
    assert sections["locations"]["score"] == 0.5
    assert sections["factions"]["score"] == 0.5
    assert sections["events"]["score"] == 0.2
    assert sections["outline"]["score"] == 0.3333
    assert sections["relations"]["done"] is False


def test_bible_missing_project(client) -> None:
    assert client.get("/api/projects/nope/bible").status_code == 404
