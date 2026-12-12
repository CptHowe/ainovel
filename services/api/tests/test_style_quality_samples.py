import json
from pathlib import Path

from app.schemas.style import StyleGuidePayload, StyleStats

FIXTURE = Path(__file__).parent / "fixtures" / "style_quality_samples.json"


def test_style_quality_samples_are_valid() -> None:
    payload = json.loads(FIXTURE.read_text(encoding="utf-8"))
    StyleGuidePayload.model_validate(payload["guide"])
    StyleStats.model_validate(payload["target_stats"])

    samples = payload["samples"]
    assert len(samples) >= 3
    assert len({sample["id"] for sample in samples}) == len(samples)
    assert all(len(sample["prompt"]) >= 10 for sample in samples)
