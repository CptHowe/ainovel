import json

from app.llm.base import LLMError, LLMResult
from app.llm.fake import FakeLLM
from app.schemas.patch import PatchItemProposal, PatchProposal


def parse_events(text: str) -> list[tuple[str, dict]]:
    events: list[tuple[str, dict]] = []
    for block in text.strip().split("\n\n"):
        if not block.strip():
            continue
        name = None
        data_lines: list[str] = []
        for line in block.split("\n"):
            if line.startswith("event:"):
                name = line[6:].strip()
            elif line.startswith("data:"):
                data_lines.append(line[5:].strip())
        if name and data_lines:
            events.append((name, json.loads("\n".join(data_lines))))
    return events


def make_project(client, title: str = "对话项目") -> str:
    return client.post("/api/projects", json={"title": title}).json()["id"]


def test_chat_streams_patch_and_accepts_it(client_factory) -> None:
    llm = FakeLLM(
        [
            LLMResult(
                reply="已为主角补充设定。",
                patch=PatchProposal(
                    summary="新增主角沈砚",
                    items=[
                        PatchItemProposal(
                            op="create",
                            kind="entity",
                            payload={
                                "type": "character",
                                "name": "沈砚",
                                "summary": "边城出身",
                                "aliases_json": [],
                                "attributes_json": {},
                                "status": "draft",
                            },
                        )
                    ],
                ),
                next_step="characters",
            )
        ]
    )
    client = client_factory(llm)
    project_id = make_project(client)
    session = client.post(
        f"/api/projects/{project_id}/chat/sessions", json={"mode": "guided"}
    ).json()

    response = client.post(
        f"/api/projects/{project_id}/chat/sessions/{session['id']}/messages",
        json={"content": "请补全主角"},
    )
    assert response.status_code == 200
    events = parse_events(response.text)
    names = [name for name, _ in events]
    assert "message_delta" in names
    assert "patch_created" in names
    assert "done" in names

    patch = next(data["patch"] for name, data in events if name == "patch_created")
    assert patch["items"][0]["status"] == "pending"

    accepted = client.post(f"/api/patches/{patch['id']}/accept", json={"item_ids": []})
    assert accepted.status_code == 200
    assert accepted.json()["status"] == "accepted"

    bible = client.get(f"/api/projects/{project_id}/bible").json()
    assert [entity["name"] for entity in bible["entities"]] == ["沈砚"]

    detail = client.get(
        f"/api/projects/{project_id}/chat/sessions/{session['id']}"
    ).json()
    assert detail["current_step"] == "characters"
    assert detail["messages"][0]["role"] == "user"
    assert detail["messages"][1]["patch_id"] == patch["id"]


def test_list_sessions_and_reload_history(client_factory) -> None:
    llm = FakeLLM([LLMResult(reply="上一轮回答。", patch=None, next_step=None)])
    client = client_factory(llm)
    project_id = make_project(client, "历史项目")
    session = client.post(
        f"/api/projects/{project_id}/chat/sessions", json={"mode": "free"}
    ).json()
    response = client.post(
        f"/api/projects/{project_id}/chat/sessions/{session['id']}/messages",
        json={"content": "上一轮问题"},
    )
    assert response.status_code == 200

    sessions = client.get(f"/api/projects/{project_id}/chat/sessions")
    assert sessions.status_code == 200
    body = sessions.json()
    assert [item["id"] for item in body] == [session["id"]]
    assert body[0]["title"] == "上一轮问题"
    assert body[0]["archived"] is False

    renamed = client.patch(
        f"/api/projects/{project_id}/chat/sessions/{session['id']}",
        json={"title": "雪夜对话"},
    )
    assert renamed.status_code == 200
    assert renamed.json()["title"] == "雪夜对话"

    archived = client.patch(
        f"/api/projects/{project_id}/chat/sessions/{session['id']}",
        json={"archived": True},
    )
    assert archived.status_code == 200
    assert archived.json()["archived"] is True
    assert client.get(f"/api/projects/{project_id}/chat/sessions").json() == []
    all_sessions = client.get(
        f"/api/projects/{project_id}/chat/sessions", params={"include_archived": True}
    ).json()
    assert [item["id"] for item in all_sessions] == [session["id"]]

    restored = client.patch(
        f"/api/projects/{project_id}/chat/sessions/{session['id']}",
        json={"archived": False},
    )
    assert restored.status_code == 200
    assert [item["id"] for item in client.get(
        f"/api/projects/{project_id}/chat/sessions"
    ).json()] == [session["id"]]

    detail = client.get(f"/api/projects/{project_id}/chat/sessions/{session['id']}")
    assert detail.status_code == 200
    messages = detail.json()["messages"]
    assert [(item["role"], item["content"]) for item in messages] == [
        ("user", "上一轮问题"),
        ("assistant", "上一轮回答。"),
    ]

    deleted = client.delete(f"/api/projects/{project_id}/chat/sessions/{session['id']}")
    assert deleted.status_code == 204
    assert client.get(f"/api/projects/{project_id}/chat/sessions").json() == []
    missing = client.get(f"/api/projects/{project_id}/chat/sessions/{session['id']}")
    assert missing.status_code == 404


def test_chat_llm_error_keeps_user_message(client_factory) -> None:
    client = client_factory(FakeLLM(error=LLMError("llm_unavailable", "模型超时")))
    project_id = make_project(client, "错误项目")
    session = client.post(
        f"/api/projects/{project_id}/chat/sessions", json={"mode": "free"}
    ).json()

    response = client.post(
        f"/api/projects/{project_id}/chat/sessions/{session['id']}/messages",
        json={"content": "你好"},
    )
    events = parse_events(response.text)
    names = [name for name, _ in events]
    assert "error" in names
    assert "done" in names

    detail = client.get(
        f"/api/projects/{project_id}/chat/sessions/{session['id']}"
    ).json()
    assert [message["role"] for message in detail["messages"]] == ["user"]
    assert detail["messages"][0]["content"] == "你好"


def test_chat_context_contains_matched_entity(client_factory) -> None:
    llm = FakeLLM()
    client = client_factory(llm)
    project_id = make_project(client, "上下文项目")
    client.post(
        f"/api/projects/{project_id}/entities",
        json={"type": "character", "name": "沈砚", "summary": "边城刀客"},
    )
    session = client.post(
        f"/api/projects/{project_id}/chat/sessions", json={"mode": "free"}
    ).json()

    client.post(
        f"/api/projects/{project_id}/chat/sessions/{session['id']}/messages",
        json={"content": "沈砚是谁"},
    )
    assert "沈砚" in llm.calls[0]["context"]
