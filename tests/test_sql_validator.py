from __future__ import annotations

from nl2sql.sql_validator import validate_select

ALLOWED = frozenset({"batting_career", "matches"})


def test_validate_select_accepts_simple_select_and_forces_limit():
    result = validate_select(
        "SELECT player, runs FROM batting_career ORDER BY runs DESC",
        allowed_tables=ALLOWED,
        max_rows=100,
    )
    assert result.ok is True
    assert result.final_sql is not None
    assert "LIMIT 100" in result.final_sql.upper()


def test_validate_select_rejects_drop():
    result = validate_select("DROP TABLE batting_career", allowed_tables=ALLOWED, max_rows=100)
    assert result.ok is False


def test_validate_select_rejects_unknown_table():
    result = validate_select(
        "SELECT * FROM sqlite_master",
        allowed_tables=ALLOWED,
        max_rows=100,
    )
    assert result.ok is False


def test_validate_select_rejects_multi_statement():
    result = validate_select(
        "SELECT 1 FROM batting_career; DROP TABLE batting_career",
        allowed_tables=ALLOWED,
        max_rows=100,
    )
    assert result.ok is False
