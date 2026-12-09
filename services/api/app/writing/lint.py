import re
import statistics
from collections import Counter

from app.writing.rules import (
    DEFAULT_BANNED_PHRASES,
    DIALOGUE_MAX,
    DIALOGUE_MIN,
    LENGTH_TOLERANCE,
    MARKDOWN_PATTERNS,
    SAME_LENGTH_RUN,
    SENTENCE_MAX,
    SENTENCE_MIN,
    SENTENCE_STDEV_MIN,
    TELLING_PHRASES,
)
from app.writing.schemas import LintIssue, LintReport, StyleGuide

SENTENCE_RE = re.compile(r"[^。！？!?…\n]+[。！？!?…]?")
DIALOGUE_RE = re.compile(r"[“\"]([^”\"]*)[”\"]")


def count_words(text: str) -> int:
    return len(re.sub(r"\s+", "", text))


def _sentences(text: str) -> list[str]:
    return [item.strip() for item in SENTENCE_RE.findall(text) if item.strip()]


def _add(report: LintReport, level: str, code: str, message: str, samples: list[str]) -> None:
    report.issues.append(LintIssue(level=level, code=code, message=message, samples=samples[:3]))


def lint_chapter(text: str, target_words: int, guide: StyleGuide | None = None) -> LintReport:
    report = LintReport()
    banned = tuple(guide.banned_phrases) if guide and guide.banned_phrases else DEFAULT_BANNED_PHRASES
    words = count_words(text)
    sentences = _sentences(text)
    report.metrics["word_count"] = float(words)
    report.metrics["sentence_count"] = float(len(sentences))

    deviation = abs(words - target_words) / max(target_words, 1)
    report.metrics["length_deviation"] = round(deviation, 4)
    if deviation > LENGTH_TOLERANCE:
        _add(
            report,
            "fail",
            "word_count",
            f"字数偏离目标 {deviation:.0%}",
            [f"目标 {target_words}，实际 {words}"],
        )
    elif deviation > 0.08:
        _add(report, "warn", "word_count", f"字数偏离目标 {deviation:.0%}", [])

    hits = [phrase for phrase in banned if phrase in text]
    for phrase in hits:
        _add(report, "warn", "banned_phrase", f"出现陈词滥调：{phrase}", [phrase])
    if hits and sum(text.count(phrase) for phrase in hits) >= 3:
        _add(report, "fail", "banned_phrase_density", "陈词滥调重复过多", hits)

    for pattern in MARKDOWN_PATTERNS:
        if pattern in text:
            _add(report, "fail", "markdown_format", f"正文包含 Markdown 标记：{pattern}", [pattern])
            break

    lengths = [count_words(sentence) for sentence in sentences]
    if lengths:
        mean = statistics.fmean(lengths)
        stdev = statistics.pstdev(lengths) if len(lengths) > 1 else 0.0
        report.metrics["sentence_mean"] = round(mean, 2)
        report.metrics["sentence_stdev"] = round(stdev, 2)
        if mean < SENTENCE_MIN or mean > SENTENCE_MAX:
            _add(report, "fail", "sentence_length", f"平均句长 {mean:.1f} 不在 8–45 字", [])
        elif stdev < SENTENCE_STDEV_MIN:
            _add(report, "warn", "sentence_variance", f"句长标准差 {stdev:.1f} 偏低", [])
        run = 1
        for previous, current in zip(lengths, lengths[1:], strict=False):
            run = run + 1 if abs(previous - current) <= 5 else 1
            if run >= SAME_LENGTH_RUN:
                _add(report, "warn", "same_length_run", "连续多句长度过于接近", [])
                break

    paragraphs = [part for part in re.split(r"\n+", text) if part.strip()]
    if paragraphs:
        avg_paragraph = statistics.fmean(count_words(part) for part in paragraphs)
        report.metrics["paragraph_mean"] = round(avg_paragraph, 2)
        if not 40 <= avg_paragraph <= 200:
            _add(report, "warn", "paragraph_length", f"平均段落长度 {avg_paragraph:.0f} 字", [])

    dialogue_chars = sum(len(match) for match in DIALOGUE_RE.findall(text))
    ratio = dialogue_chars / max(words, 1)
    report.metrics["dialogue_ratio"] = round(ratio, 4)
    if not DIALOGUE_MIN <= ratio <= DIALOGUE_MAX:
        _add(report, "warn", "dialogue_ratio", f"对话占比 {ratio:.0%}", [])

    grams = [text[index : index + 4] for index in range(0, max(len(text) - 3, 0))]
    repeated = [gram for gram, count in Counter(grams).items() if count > 3 and not gram.isspace()]
    if repeated:
        _add(report, "warn", "repeated_phrase", "存在高频重复四字片段", repeated)

    telling = sum(text.count(phrase) for phrase in TELLING_PHRASES)
    density = telling / max(words / 1000, 1)
    report.metrics["telling_density"] = round(density, 2)
    if density > 3:
        _add(report, "warn", "telling_density", "告知式表达密度偏高", [])

    return report
