"""Read-only query execution (SQLite or MySQL URL)."""

from __future__ import annotations

import logging
import sqlite3
import time
from pathlib import Path
from typing import Any
from urllib.parse import unquote, urlparse

from nl2sql.config import AppSettings
from nl2sql.contracts import ExecutionResult
from nl2sql.schema_catalog import resolve_analytics_database_url

logger = logging.getLogger(__name__)


def execute_query(sql: str, *, settings: AppSettings) -> ExecutionResult:
    url = resolve_analytics_database_url(settings)
    if not url:
        return ExecutionResult(error="ANALYTICS_DATABASE_URL is not configured.")

    parsed = urlparse(url)
    scheme = parsed.scheme.lower()

    try:
        if scheme in {"sqlite", "file"}:
            return _execute_sqlite(
                sql,
                parsed,
                max_rows=settings.max_result_rows,
                timeout_seconds=settings.query_timeout_seconds,
            )
        if scheme in {"mysql", "mysql+connector"}:
            return ExecutionResult(
                error=(
                    "MySQL execution is not wired. Use a read-only user and set "
                    "MAX_EXECUTION_TIME to QUERY_TIMEOUT_SECONDS on that account."
                )
            )
    except Exception as exc:  # noqa: BLE001 — return typed error to pipeline
        logger.warning("query_execution_failed", exc_info=exc)
        return ExecutionResult(error=str(exc))

    return ExecutionResult(error=f"Unsupported database URL scheme: {scheme}")


def _execute_sqlite(
    sql: str,
    parsed: Any,
    *,
    max_rows: int,
    timeout_seconds: int,
) -> ExecutionResult:
    path = unquote(parsed.path or "")
    if path.startswith("/") and len(path) > 2 and path[2] == ":":
        path = path[1:]
    if path == "/:memory:" or path == ":memory:":
        db_path = ":memory:"
    else:
        db_path = str(Path(path))

    conn = sqlite3.connect(db_path, timeout=max(timeout_seconds, 0))
    conn.row_factory = sqlite3.Row
    started = time.monotonic()

    def _abort_if_over_budget() -> int:
        # A zero budget aborts on the first check. Positive budgets abort once exceeded.
        if timeout_seconds <= 0 or time.monotonic() - started > timeout_seconds:
            return 1
        return 0

    conn.set_progress_handler(_abort_if_over_budget, 1_000)
    try:
        conn.execute("PRAGMA query_only = ON")
        cur = conn.execute(sql)
        fetched = cur.fetchmany(max_rows + 1)
        truncated = len(fetched) > max_rows
        if truncated:
            fetched = fetched[:max_rows]
        columns = [d[0] for d in cur.description] if cur.description else []
        rows = [dict(row) for row in fetched]
        return ExecutionResult(
            columns=columns,
            rows=rows,
            row_count=len(rows),
            truncated=truncated,
        )
    except sqlite3.OperationalError as exc:
        message = str(exc)
        if "interrupted" in message.lower():
            return ExecutionResult(error=f"Query exceeded {timeout_seconds}s timeout.")
        return ExecutionResult(error=message)
    finally:
        conn.set_progress_handler(None, 0)
        conn.close()