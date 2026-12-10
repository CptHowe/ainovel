from app.style.metrics import compute_stats, distance, merge_stats


def test_compute_stats_counts_core_metrics() -> None:
    text = (
        "沈砚推门，风雪从门缝里灌进来，灯焰歪了一下。\n"
        "“把刀放下。”他说。\n"
        "来客没有动，只是把双手放在桌面上。\n"
    ) * 20
    stats = compute_stats(text)
    assert stats.char_count > 0
    assert stats.sentence_mean > 0
    assert 0 <= stats.dialogue_ratio <= 1
    assert stats.paragraph_mean > 0
    assert stats.top_4grams


def test_distance_is_zero_for_same_stats() -> None:
    text = "沈砚推门。\n风雪灌进来。\n他把刀放在桌上。\n" * 20
    stats = compute_stats(text)
    assert distance(stats, stats) == 0.0


def test_merge_stats_weights() -> None:
    first = compute_stats("短句。短句。短句。\n" * 20)
    second = compute_stats("这是一个明显更长的句子，用来测试加权平均。\n" * 20)
    merged = merge_stats([(first, 0.5), (second, 0.5)])
    assert merged.sentence_mean == (first.sentence_mean + second.sentence_mean) / 2
