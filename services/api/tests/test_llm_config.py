from sqlalchemy.orm import sessionmaker

from app.services.llm_config import resolve_llm_config


def test_llm_config_defaults(client, monkeypatch) -> None:
    monkeypatch.setattr(client.app.state.settings, "llm_api_key", "")
    response = client.get("/api/settings/llm")
    assert response.status_code == 200
    body = response.json()
    assert body["provider"] == "deepseek"
    assert body["provider_label"] == "DeepSeek"
    assert body["base_url"] == "https://api.deepseek.com/v1"
    assert body["model"] == "deepseek-chat"
    assert body["available_models"] == ["deepseek-chat", "deepseek-reasoner"]
    assert body["api_key_configured"] is False
    assert body["api_key_source"] == "none"


def test_llm_config_saves_key_without_returning_it(client, monkeypatch) -> None:
    monkeypatch.setattr(client.app.state.settings, "llm_api_key", "")
    secret = "sk-deepseek-secret-1234"
    saved = client.put(
        "/api/settings/llm",
        json={"provider": "deepseek", "api_key": secret, "model": "deepseek-reasoner"},
    )
    assert saved.status_code == 200
    assert secret not in saved.text
    body = saved.json()
    assert body["api_key_configured"] is True
    assert body["api_key_hint"] == "****1234"
    assert body["api_key_source"] == "database"
    assert body["model"] == "deepseek-reasoner"

    updated = client.put("/api/settings/llm", json={"model": "deepseek-chat"})
    assert updated.status_code == 200
    assert updated.json()["api_key_configured"] is True
    assert updated.json()["model"] == "deepseek-chat"

    fetched = client.get("/api/settings/llm")
    assert secret not in fetched.text
    assert fetched.json()["api_key_hint"] == "****1234"


def test_llm_config_clear_key(client, monkeypatch) -> None:
    monkeypatch.setattr(client.app.state.settings, "llm_api_key", "")
    client.put("/api/settings/llm", json={"api_key": "sk-clear-me"})
    cleared = client.put("/api/settings/llm", json={"api_key": ""})
    assert cleared.status_code == 200
    assert cleared.json()["api_key_configured"] is False
    assert cleared.json()["api_key_hint"] == ""


def test_llm_config_rejects_unknown_model(client) -> None:
    response = client.put("/api/settings/llm", json={"model": "not-a-model"})
    assert response.status_code == 422
    assert response.json()["detail"]["code"] == "invalid_llm_model"


def test_saved_config_used_by_runtime(client, engine, monkeypatch) -> None:
    monkeypatch.setattr(client.app.state.settings, "llm_api_key", "")
    saved = client.put("/api/settings/llm", json={"api_key": "sk-runtime-key"})
    assert saved.status_code == 200

    testing_session = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)
    with testing_session() as db:
        resolved = resolve_llm_config(db, client.app.state.settings)
    assert resolved.provider == "deepseek"
    assert resolved.base_url == "https://api.deepseek.com/v1"
    assert resolved.api_key == "sk-runtime-key"
    assert resolved.model == "deepseek-chat"
    assert resolved.api_key_source == "database"
