import json
from pathlib import Path

from app.main import app

API_DIR = Path(__file__).resolve().parents[1]


def test_openapi_matches_snapshot() -> None:
    snapshot_path = API_DIR / "openapi.json"
    assert snapshot_path.exists(), "缺少 openapi.json 契约快照"
    snapshot = json.loads(snapshot_path.read_text(encoding="utf-8"))
    assert app.openapi() == snapshot
