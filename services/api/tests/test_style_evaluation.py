import time

from tests.test_style_assets import make_asset


def test_blind_evaluation_and_reveal(style_client) -> None:
    asset_id = make_asset(style_client)
    response = style_client.post(
        f"/api/style/assets/{asset_id}/evaluations",
        json={"prompt": "写一段雨夜客栈的相遇。", "target_words": 800},
    )
    assert response.status_code == 202
    evaluation_id = response.json()["id"]
    deadline = time.time() + 10
    evaluation = None
    while time.time() < deadline:
        evaluation = style_client.get(f"/api/style/evaluations/{evaluation_id}").json()
        if evaluation["variant_a_text"]:
            break
        time.sleep(0.1)
    assert evaluation is not None
    assert evaluation["revealed"] is False
    assert evaluation["mapping"] is None
    assert "candidate_distance" in evaluation["metrics_json"]

    chosen = style_client.post(
        f"/api/style/evaluations/{evaluation_id}/choose", json={"preference": "a"}
    )
    assert chosen.status_code == 200
    revealed = chosen.json()
    assert revealed["revealed"] is True
    assert revealed["mapping"] is not None

    history = style_client.get(f"/api/style/assets/{asset_id}/evaluations")
    assert history.status_code == 200
    items = history.json()
    assert len(items) == 1
    assert items[0]["id"] == evaluation_id
    assert items[0]["revealed"] is True
    assert items[0]["mapping"] is not None
