from __future__ import annotations

from nl2sql.input_guard import check_input


def test_check_input_allows_plain_question():
    result = check_input("Who has the most sixes?", max_chars=300)
    assert result.allowed is True


def test_check_input_rejects_empty_question():
    result = check_input("   ", max_chars=300)
    assert result.allowed is False


def test_check_input_rejects_overlong_question():
    result = check_input("x" * 301, max_chars=300)
    assert result.allowed is False


def test_check_input_rejects_control_characters():
    result = check_input("hello\x00world", max_chars=300)
    assert result.allowed is False
