"""文风质量回归评测（需要真实 LLM，不进入 CI）。

用法：
    uv run --project services/api python scripts/style_quality_eval.py
    uv run --project services/api python scripts/style_quality_eval.py --output data/style-quality.md

脚本读取固定样本集，比较“带风格约束”和“无风格约束”两版正文与目标统计的距离。
距离越低越接近目标风格；报告按样本展示基线与风格版的差值。
"""

from __future__ import annotations

import argparse
import asyncio
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "services" / "api"))

from app.config import get_settings  # noqa: E402
from app.schemas.style import StyleGuidePayload, StyleStats  # noqa: E402
from app.style.evaluator import generate_variants  # noqa: E402
from app.writing.llm import OpenAIWritingLLM  # noqa: E402

DEFAULT_SAMPLES = ROOT / "services" / "api" / "tests" / "fixtures" / "style_quality_samples.json"


def load_samples(path: Path) -> dict:
    payload = json.loads(path.read_text(encoding="utf-8"))
    StyleGuidePayload.model_validate(payload["guide"])
    StyleStats.model_validate(payload["target_stats"])
    if len(payload.get("samples", [])) < 3:
        raise SystemExit("样本集至少需要 3 条提示词")
    return payload


def render_report(payload: dict, results: list[dict]) -> str:
    lines = [
        "# 文风质量回归报告",
        "",
        f"- 风格：{payload['guide']['name']}",
        f"- 样本数：{len(results)}",
        "",
        "| 样本 | 基线距离 | 风格版距离 | 改善 | 胜者 |",
        "|---|---|---|---|---|",
    ]
    for item in results:
        improvement = item["baseline_distance"] - item["candidate_distance"]
        winner = (
            "风格版"
            if improvement > 0
            else "基线"
            if improvement < 0
            else "持平"
        )
        lines.append(
            f"| {item['id']} | {item['baseline_distance']:.4f} | "
            f"{item['candidate_distance']:.4f} | {improvement:+.4f} | {winner} |"
        )
    wins = sum(
        1
        for item in results
        if item["candidate_distance"] < item["baseline_distance"]
    )
    average = sum(
        item["baseline_distance"] - item["candidate_distance"] for item in results
    ) / max(len(results), 1)
    lines.extend(
        [
            "",
            f"- 风格版胜出：{wins}/{len(results)}",
            f"- 平均改善：{average:+.4f}",
            "",
            "距离为统计锚点（句长、对白占比、段长、词汇多样性）的相对差异，越低越接近目标。",
        ]
    )
    return "\n".join(lines)


async def evaluate(samples: dict, target_words: int) -> list[dict]:
    settings = get_settings()
    if not settings.llm_api_key:
        raise SystemExit("未配置 LLM_API_KEY，无法执行真实模型回归")
    llm = OpenAIWritingLLM(settings)
    guide = StyleGuidePayload.model_validate(samples["guide"]).model_dump(mode="json")
    target = StyleStats.model_validate(samples["target_stats"]).model_dump()
    results: list[dict] = []
    for sample in samples["samples"]:
        result = await generate_variants(
            llm,
            prompt=sample["prompt"],
            guide=guide,
            target_stats=target,
            target_words=target_words,
        )
        results.append(
            {
                "id": sample["id"],
                "baseline_distance": float(result.metrics["baseline_distance"]),
                "candidate_distance": float(result.metrics["candidate_distance"]),
            }
        )
    return results


def main() -> None:
    parser = argparse.ArgumentParser(description="真实 LLM 文风质量回归")
    parser.add_argument("--samples", type=Path, default=DEFAULT_SAMPLES)
    parser.add_argument("--output", type=Path, default=None)
    parser.add_argument("--target-words", type=int, default=800)
    args = parser.parse_args()

    samples = load_samples(args.samples)
    results = asyncio.run(evaluate(samples, args.target_words))
    report = render_report(samples, results)
    print(report)
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(report, encoding="utf-8")


if __name__ == "__main__":
    main()
