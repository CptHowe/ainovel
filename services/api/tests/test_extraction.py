import json

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import sessionmaker

from app.db import get_db
from app.main import create_app
from app.writing.llm import WritingLLMError
from tests.scripted_writing_llm import ScriptedWritingLLM

SAMPLE_TEXT = "边城刀客沈砚与药铺掌柜苏晚是旧识。边城是北境小城，流传血契：违誓者遭反噬。"

SAMPLE_EXTRACTION = {
    "title": "长夜将明",
    "genre": "玄幻",
    "theme": "信念与代价",
    "tone": "冷峻",
    "pov": "第三人称限知",
    "synopsis": "边城刀客沈砚卷入旧案，与药铺掌柜苏晚重逢。",
    "entities": [
        {
            "type": "character",
            "name": "沈砚",
            "aliases": ["阿砚"],
            "summary": "边城刀客",
            "attributes": {"goal": "查清旧案", "age": 24},
        },
        {
            "type": "character",
            "name": "苏晚",
            "aliases": [],
            "summary": "药铺掌柜",
            "attributes": {},
        },
        {
            "type": "location",
            "name": "边城",
            "aliases": [],
            "summary": "北境边城",
            "attributes": {"region": "北境"},
        },
        {
            "type": "rule",
            "name": "血契",
            "aliases": [],
            "summary": "以血立誓",
            "attributes": {"content": "违誓者遭反噬"},
        },
    ],
    "relations": [
        {
            "source": "沈砚",
            "target": "苏晚",
            "type": "ally",
            "label": "旧识",
            "description": "彼此信任",
            "directed": False,
            "strength": 4,
        },
        {
            "source": "阿砚",
            "target": "边城",
            "type": "located_in",
            "label": "居于",
            "description": "",
            "directed": True,
            "strength": 3,
        },
        {
            "source": "沈砚",
            "target": "不存在的人",
            "type": "enemy",
            "label": "",
            "description": "",
            "directed": True,
            "strength": 3,
        },
        {
            "source": "沈砚",
            "target": "沈砚",
            "type": "self",
            "label": "",
            "description": "",
            "directed": True,
            "strength": 3,
        },
    ],
}


@pytest.fixture()
def extract_client(engine):
    def build(llm):
        testing_session = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)
        app = create_app(writing_llm=llm, session_factory=testing_session)

        def override_get_db():
            with testing_session() as session:
                yield session

        app.dependency_overrides[get_db] = override_get_db
        return TestClient(app)

    return build


def test_extract_returns_preview_without_persisting(extract_client) -> None:
    llm = ScriptedWritingLLM(jsons=[json.dumps(SAMPLE_EXTRACTION, ensure_ascii=False)])
    with extract_client(llm) as client:
        response = client.post("/api/projects/extract", json={"text": SAMPLE_TEXT})
        assert response.status_code == 200
        body = response.json()
        assert body["title"] == "长夜将明"
        assert body["genre"] == "玄幻"
        assert body["theme"] == "信念与代价"
        assert body["synopsis"] == "边城刀客沈砚卷入旧案，与药铺掌柜苏晚重逢。"
        assert [entity["name"] for entity in body["entities"]] == ["沈砚", "苏晚", "边城", "血契"]
        assert body["entities"][0]["attributes"]["age"] == "24"
        assert [
            (relation["source"], relation["target"], relation["type"])
            for relation in body["relations"]
        ] == [("沈砚", "苏晚", "ally"), ("沈砚", "边城", "located_in")]
        assert client.get("/api/projects").json() == []
    assert len(llm.calls) == 1
    assert SAMPLE_TEXT in llm.calls[0]["messages"][0]["content"]


def test_commit_creates_project_with_bible(extract_client) -> None:
    llm = ScriptedWritingLLM(jsons=[json.dumps(SAMPLE_EXTRACTION, ensure_ascii=False)])
    with extract_client(llm) as client:
        preview = client.post("/api/projects/extract", json={"text": SAMPLE_TEXT}).json()
        created = client.post("/api/projects/extract/commit", json=preview)
        assert created.status_code == 201
        project_id = created.json()["id"]
        bible = client.get(f"/api/projects/{project_id}/bible").json()

    assert bible["project"]["title"] == "长夜将明"
    assert bible["project"]["genre"] == "玄幻"
    assert bible["project"]["theme"] == "信念与代价"
    entities = {entity["name"]: entity for entity in bible["entities"]}
    assert set(entities) == {"沈砚", "苏晚", "边城", "血契"}
    assert entities["沈砚"]["aliases_json"] == ["阿砚"]
    assert entities["沈砚"]["attributes_json"]["age"] == "24"
    assert entities["血契"]["type"] == "rule"
    pairs = {(relation["source_id"], relation["target_id"]) for relation in bible["relations"]}
    assert (entities["沈砚"]["id"], entities["苏晚"]["id"]) in pairs
    assert (entities["沈砚"]["id"], entities["边城"]["id"]) in pairs
    assert len(bible["relations"]) == 2
    assert all(relation["status"] == "draft" for relation in bible["relations"])


def test_extract_rejects_empty_text(extract_client) -> None:
    with extract_client(ScriptedWritingLLM()) as client:
        response = client.post("/api/projects/extract", json={"text": ""})
        assert response.status_code == 422


def test_extract_maps_llm_errors(extract_client) -> None:
    llm = ScriptedWritingLLM(error=WritingLLMError("llm_not_configured", "请配置 API Key"))
    with extract_client(llm) as client:
        response = client.post("/api/projects/extract", json={"text": SAMPLE_TEXT})
        assert response.status_code == 503
        assert response.json()["detail"]["code"] == "llm_not_configured"


def test_extract_retries_invalid_output(extract_client) -> None:
    llm = ScriptedWritingLLM(
        jsons=["not-json", json.dumps(SAMPLE_EXTRACTION, ensure_ascii=False)]
    )
    with extract_client(llm) as client:
        response = client.post("/api/projects/extract", json={"text": SAMPLE_TEXT})
        assert response.status_code == 200
    assert len(llm.calls) == 2


def test_extract_reports_invalid_output(extract_client) -> None:
    llm = ScriptedWritingLLM(jsons=["not-json", "still-not-json"])
    with extract_client(llm) as client:
        response = client.post("/api/projects/extract", json={"text": SAMPLE_TEXT})
        assert response.status_code == 502
        assert response.json()["detail"]["code"] == "invalid_llm_output"
