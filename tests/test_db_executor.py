from __future__ import annotations

import sqlite3

from nl2sql.config import AppSettings
from nl2sql.db_executor import execute_query


def _settings(db: object, *, timeout: int = 5) -> AppSettings:
    return AppSettings(
        django_secret_key="test",
        analytics_database_url=f"sqlite:///{db.as_posix()}",
        query_timeout_seconds=timeout,
    )


def test_execute_query_rejects_writes(tmp_path):
    db = tmp_path / "analytics.db"
    conn = sqlite3.connect(db)
    conn.execute("CREATE TABLE batting_career (player TEXT, runs INTEGER)")
    conn.commit()
    conn.close()

    result = execute_query("INSERT INTO batting_career VALUES ('A', 1)", settings=_settings(db))
    assert result.error
    assert result.rows == []


def test_execute_query_aborts_when_statement_exceeds_timeout(tmp_path):
    db = tmp_path / "analytics.db"
    conn = sqlite3.connect(db)
    conn.execute("CREATE TABLE nums (n INTEGER)")
    conn.executemany("INSERT INTO nums VALUES (?)", [(i,) for i in range(40)])
    conn.commit()
    conn.close()

    result = execute_query(
        "SELECT SUM(a.n + b.n + c.n) FROM nums a, nums b, nums c",
        settings=_settings(db, timeout=0),
    )
    assert result.error
    assert "timeout" in result.error.lower()
