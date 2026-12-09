"""Offline scores for the gold set. No LLM judge."""

from __future__ import annotations

import json
import re
from typing import Any

_NUMBER = re.compile(r"-?\d+(?:\.\d+)?")


def summary_numbers_are_in_rows(
    summary: str | None,
    rows: list[dict[str, Any]] | None,
) -> tuple[bool, str]:
    """Every number in the summary must appear as a value in the result rows."""
    if not summary or not summary.strip():
        return True, "No summary to check."
    allowed = _row_number_tokens(rows or [])
    missing = [token for token in _NUMBER.findall(summary) if token not in allowed]
    if missing:
        return False, f"Summary numbers not in rows: {', '.join(missing)}."
    return True, "Summary numbers are present in the result rows."


def route_matches(actual: str | None, expected: str | None) -> bool:
    return bool(expected) and actual == expected


def result_sets_match(
    actual_rows: list[dict[str, Any]] | None,
    gold_rows: list[dict[str, Any]] | None,
) -> bool:
    return _normalize_rows(actual_rows or []) == _normalize_rows(gold_rows or [])


def aggregate(records: list[dict[str, Any]]) -> dict[str, float | int]:
    """Headline rates. Execution accuracy uses only rows that ran gold SQL."""
    scored = [row for row in records if not row.get("skipped")]
    execution = [row for row in scored if row.get("gold_sql")]
    sql_cases = [row for row in scored if row.get("expected_route") == "SQL_QUERY"]
    refuse_cases = [
        row
        for row in scored
        if row.get("expected_status") in {"refused", "clarify"}
    ]

    def _rate(rows: list[dict[str, Any]], key: str) -> float:
        if not rows:
            return 0.0
        hits = sum(1 for row in rows if row.get(key))
        return round(hits / len(rows), 4)

    latencies = sorted(int(row.get("latency_ms") or 0) for row in scored)
    p95 = latencies[min(len(latencies) - 1, int(0.95 * (len(latencies) - 1)))] if latencies else 0
    return {
        "questions": len(scored),
        "skipped": sum(1 for row in records if row.get("skipped")),
        "route_accuracy": _rate(scored, "route_ok"),
        "execution_accuracy": _rate(execution, "execution_ok"),
        "execution_questions": len(execution),
        "valid_sql_rate": _rate(sql_cases, "valid_sql"),
        "refuse_clarify_accuracy": _rate(refuse_cases, "status_ok"),
        "summary_faithfulness": _rate(scored, "faithful"),
        "p95_latency_ms": p95,
    }


def _row_number_tokens(rows: list[dict[str, Any]]) -> set[str]:
    tokens: set[str] = set()
    for row in rows:
        for value in row.values():
            tokens.update(_NUMBER.findall(str(value)))
    return tokens


def _normalize_rows(rows: list[dict[str, Any]]) -> list[str]:
    return sorted(json.dumps(row, sort_keys=True, default=str) for row in rows)
