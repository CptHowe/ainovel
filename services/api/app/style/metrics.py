import math
import re
import statistics
from collections import Counter

from app.schemas.style import StyleStats

SENTENCE_RE = re.compile(r"[^。！？!?…\n]+[。！？!?…]?")
DIALOGUE_RE = re.compile(r"[“\"]([^”\"]*)[”\"]")
PUNCTUATION = {"，": "comma", "。": "period", "！": "exclamation", "？": "question", "…": "ellipsis"}


def count_words(text: str) -> int:
    return len(re.sub(r"\s+", "", text))


def _sentences(text: str) -> list[str]:
    return [item.strip() for item in SENTENCE_RE.findall(text) if item.strip()]


def compute_stats(text: str) -> StyleStats:
    words = count_words(text)
    sentences = _sentences(text)
    lengths = [count_words(item) for item in sentences]
    paragraphs = [part for part in re.split(r"\n+", text) if part.strip()]
    dialogue_chars = sum(len(match) for match in DIALOGUE_RE.findall(text))
    punctuation: dict[str, float] = {}
    for mark, key in PUNCTUATION.items():
        punctuation[key] = round(text.count(mark) / max(words, 1), 4)
    grams = [text[index : index + 4] for index in range(max(len(text) - 3, 0))]
    top = [
        [gram, count]
        for gram, count in Counter(grams).most_common(20)
        if count >= 3 and not gram.isspace()
    ]
    return StyleStats(
        char_count=words,
        sentence_mean=round(statistics.fmean(lengths), 2) if lengths else 0.0,
        sentence_stdev=round(statistics.pstdev(lengths), 2) if len(lengths) > 1 else 0.0,
        dialogue_ratio=round(dialogue_chars / max(words, 1), 4),
        paragraph_mean=round(
            statistics.fmean(count_words(part) for part in paragraphs), 2
        )
        if paragraphs
        else 0.0,
        lexical_diversity=round(len(set(re.sub(r"\s+", "", text))) / max(words, 1), 4),
        punctuation_ratios=punctuation,
        top_4grams=top,
    )


def distance(target: StyleStats, candidate: StyleStats) -> float:
    parts = [
        abs(target.sentence_mean - candidate.sentence_mean) / 45,
        abs(target.sentence_stdev - candidate.sentence_stdev) / 20,
        abs(target.dialogue_ratio - candidate.dialogue_ratio),
        abs(target.paragraph_mean - candidate.paragraph_mean) / 200,
        abs(target.lexical_diversity - candidate.lexical_diversity),
    ]
    return round(sum(parts) / len(parts), 4)


def merge_stats(items: list[tuple[StyleStats, float]]) -> StyleStats:
    total = sum(weight for _, weight in items)
    if total <= 0:
        return StyleStats()
    normalized = [(stats, weight / total) for stats, weight in items]

    def weighted(getter) -> float:
        return sum(getter(stats) * weight for stats, weight in normalized)

    gram_scores: dict[str, float] = {}
    for stats, weight in normalized:
        for gram, count in stats.top_4grams:
            gram_scores[gram] = gram_scores.get(gram, 0.0) + count * weight
    top = [[gram, int(score)] for gram, score in sorted(gram_scores.items(), key=lambda item: -item[1])[:20]]
    punctuation_keys = {key for stats, _ in normalized for key in stats.punctuation_ratios}
    return StyleStats(
        char_count=int(weighted(lambda item: item.char_count)),
        sentence_mean=round(weighted(lambda item: item.sentence_mean), 2),
        sentence_stdev=round(
            math.sqrt(weighted(lambda item: item.sentence_stdev ** 2)), 2
        ),
        dialogue_ratio=round(weighted(lambda item: item.dialogue_ratio), 4),
        paragraph_mean=round(weighted(lambda item: item.paragraph_mean), 2),
        lexical_diversity=round(weighted(lambda item: item.lexical_diversity), 4),
        punctuation_ratios={
            key: round(weighted(lambda item, key=key: item.punctuation_ratios.get(key, 0.0)), 4)
            for key in punctuation_keys
        },
        top_4grams=top,
    )
