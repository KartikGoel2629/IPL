"""Run the gold set through run_pipeline and score it offline."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from nl2sql.config import AppSettings
from nl2sql.db_executor import execute_query
from nl2sql.pipeline import run_pipeline

from evals.scoring import (
    aggregate,
    result_sets_match,
    route_matches,
    summary_numbers_are_in_rows,
)

_GOLD_PATH = Path(__file__).resolve().parent / "gold" / "questions.jsonl"


def load_gold(path: Path | None = None, *, split: str = "all") -> list[dict[str, Any]]:
    source = path or _GOLD_PATH
    rows: list[dict[str, Any]] = []
    for line in source.read_text(encoding="utf-8").splitlines():
        stripped = line.strip()
        if not stripped:
            continue
        row = json.loads(stripped)
        if split != "all" and row.get("split") != split:
            continue
        rows.append(row)
    return rows


def evaluate_gold(
    questions: list[dict[str, Any]],
    *,
    settings: AppSettings,
) -> list[dict[str, Any]]:
    records: list[dict[str, Any]] = []
    for item in questions:
        trace = run_pipeline(item["question"], settings=settings)
        response = trace.response
        if response is None:
            records.append({**item, "skipped": "pipeline returned no response"})
            continue
        record = _score_one(item, response, settings=settings)
        records.append(record)
    return records


def _score_one(item: dict[str, Any], response: Any, *, settings: AppSettings) -> dict[str, Any]:
    record: dict[str, Any] = {
        "id": item.get("id"),
        "question": item["question"],
        "split": item.get("split"),
        "difficulty": item.get("difficulty"),
        "expected_route": item.get("expected_route"),
        "expected_status": item.get("expected_status"),
        "gold_sql": item.get("gold_sql"),
        "route": response.route.value if response.route else None,
        "status": response.status.value,
        "l2": response.l2.value if response.l2 else None,
        "summary": response.summary,
        "message": response.message,
        "rows": response.rows,
        "sql": response.sql,
        "outcome": response.outcome.value if response.outcome else None,
        "latency_ms": response.latency_ms,
        "repair_attempt": response.repair_attempt,
        "prompt_tokens": response.prompt_tokens,
        "completion_tokens": response.completion_tokens,
    }
    record["route_ok"] = route_matches(record["route"], item.get("expected_route"))
    record["status_ok"] = response.status.value == item.get("expected_status")
    faithful, reason = summary_numbers_are_in_rows(response.summary, response.rows)
    record["faithful"] = faithful
    record["faithfulness_reason"] = reason
    record["valid_sql"] = bool(response.sql) and response.error_code is None and response.rows is not None
    if response.status.value == "error":
        record["valid_sql"] = False

    gold_sql = item.get("gold_sql")
    if gold_sql:
        if not settings.is_analytics_configured:
            record["skipped"] = "analytics database is not configured"
            record["execution_ok"] = False
        else:
            gold = execute_query(gold_sql, settings=settings)
            record["execution_ok"] = gold.error is None and result_sets_match(response.rows, gold.rows)
            if gold.error:
                record["gold_error"] = gold.error
    return record


def summarize(records: list[dict[str, Any]]) -> dict[str, float | int]:
    return aggregate(records)
