from __future__ import annotations

import sqlite3

from nl2sql.config import AppSettings
from nl2sql.contracts import SqlCandidate
from nl2sql.pipeline import run_pipeline


def test_repair_disabled_calls_generator_once(monkeypatch, tmp_path):
    calls: list[int] = []

    def _bad(*_args, **kwargs):
        attempt = kwargs["repair_attempt"]
        calls.append(attempt)
        return SqlCandidate(sql="DELETE FROM batting_career", repair_attempt=attempt)

    monkeypatch.setattr("nl2sql.pipeline.generate_sql", _bad)
    trace = run_pipeline("Who has scored the most runs?", settings=_ready(tmp_path, repairs=0))
    assert calls == [0]
    assert trace.response is not None
    assert trace.response.outcome.value == "error"


def test_repair_retries_once_after_validation_failure(monkeypatch, tmp_path):
    calls: list[int] = []

    def _bad(*_args, **kwargs):
        attempt = kwargs["repair_attempt"]
        calls.append(attempt)
        return SqlCandidate(sql="DELETE FROM batting_career", repair_attempt=attempt)

    monkeypatch.setattr("nl2sql.pipeline.generate_sql", _bad)
    trace = run_pipeline("Who has scored the most runs?", settings=_ready(tmp_path, repairs=1))
    assert calls == [0, 1]
    assert trace.response is not None
    assert trace.response.repair_attempt == 1


def _ready(tmp_path, *, repairs: int) -> AppSettings:
    db = tmp_path / "analytics.db"
    conn = sqlite3.connect(db)
    conn.execute("CREATE TABLE batting_career (player TEXT, runs INTEGER)")
    conn.execute("INSERT INTO batting_career VALUES ('V Kohli', 1)")
    conn.commit()
    conn.close()
    return AppSettings(
        django_secret_key="test",
        analytics_database_url=f"sqlite:///{db.as_posix()}",
        sql_use_templates=True,
        sql_max_repair_attempts=repairs,
        sarvam_api_key="",
    )
