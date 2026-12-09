from app.writing.lint import count_words, lint_chapter


def test_count_words_ignores_whitespace() -> None:
    assert count_words("沈砚 拔刀。\n雪落。") == 8


def test_lint_flags_banned_phrase_and_markdown() -> None:
    text = "## 标题\n他嘴角勾起，眼中闪过一丝寒意。" + "风雪压城。" * 200
    report = lint_chapter(text, target_words=count_words(text))
    codes = {issue.code for issue in report.issues}
    assert "banned_phrase" in codes
    assert "markdown_format" in codes
    assert report.has_fail is True


def test_clean_text_passes_format_and_length() -> None:
    text = "沈砚推门。\n风雪灌进来，灯焰歪了一下。\n他把刀放在桌上，没有说话。" * 20
    report = lint_chapter(text, target_words=count_words(text))
    assert "markdown_format" not in {issue.code for issue in report.issues}
