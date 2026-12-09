from __future__ import annotations

import sqlite3

from nl2sql.config import AppSettings
from nl2sql.contracts import L2Intent, QueryStatus, Route
from nl2sql.llm.sarvam import SarvamError
from nl2sql.pipeline import ask, run_pipeline


def test_ask_refused_when_analytics_db_missing(monkeypatch):
    monkeypatch.setattr(
        "nl2sql.schema_catalog.default_analytics_sqlite_url",
        lambda: "",
    )
    settings = AppSettings(django_secret_key="test", django_debug=True)
    result = ask("Who has scored the most runs?", settings=settings)
    assert result.status is QueryStatus.REFUSED
    assert result.error_code == "SCHEMA_PENDING"


def test_ask_returns_rows_against_default_sqlite_if_present():
    settings = AppSettings(
        django_secret_key="test",
        django_debug=True,
        sarvam_api_key="",
        sql_use_templates=True,
    )
    result = ask("Who has scored the most runs?", settings=settings)
    if not result.rows:
        return  # local DB not built; other tests cover explicit sqlite
    assert result.status is QueryStatus.OK
    assert result.route is Route.SQL_QUERY
    assert result.l2 is L2Intent.BATTING_CAREER_VOLUME
    assert result.summary is not None


def test_ask_refused_when_l2_table_missing_from_sqlite(tmp_path):
    db = tmp_path / "analytics.db"
    conn = sqlite3.connect(db)
    conn.execute("CREATE TABLE batting_career (player TEXT, runs INTEGER)")
    conn.execute("INSERT INTO batting_career VALUES ('V Kohli', 9000)")
    conn.commit()
    conn.close()

    settings = AppSettings(
        django_secret_key="test",
        analytics_database_url=f"sqlite:///{db.as_posix()}",
        sarvam_api_key="",
        sql_use_templates=True,
    )
    result = ask("which wicket keeper is best", settings=settings)
    assert result.status is QueryStatus.REFUSED
    assert result.error_code == "SCHEMA_STALE"
    assert "keeping_career" in (result.message or "")
    assert "load_analytics_sqlite" in (result.message or "")


def test_pipeline_executes_on_sqlite(tmp_path):
    db = tmp_path / "analytics.db"
    conn = sqlite3.connect(db)
    conn.execute("CREATE TABLE batting_career (player TEXT, runs INTEGER)")
    conn.execute("INSERT INTO batting_career VALUES ('V Kohli', 9000)")
    conn.execute("INSERT INTO batting_career VALUES ('R Sharma', 7000)")
    conn.commit()
    conn.close()

    settings = AppSettings(
        django_secret_key="test",
        analytics_database_url=f"sqlite:///{db.as_posix()}",
        sarvam_api_key="",
        sql_use_templates=True,
    )
    trace = run_pipeline("Who has scored the most runs?", settings=settings)
    assert trace.response is not None
    assert trace.response.status is QueryStatus.OK
    assert trace.response.rows
    assert trace.response.rows[0]["player"] == "V Kohli"
    assert trace.response.summary
    assert trace.response.outcome.value == "success"
    assert trace.response.tables == ["batting_career"]


def test_pipeline_returns_error_not_raise_on_sarvam_failure(monkeypatch, tmp_path):
    import sqlite3

    db = tmp_path / "analytics.db"
    conn = sqlite3.connect(db)
    conn.execute("CREATE TABLE batting_career (player TEXT, runs INTEGER)")
    conn.execute("INSERT INTO batting_career VALUES ('A', 1)")
    conn.commit()
    conn.close()

    def _fail(*_args, **_kwargs):
        raise SarvamError("Sarvam returned empty content.")

    monkeypatch.setattr("nl2sql.sql_generator.SarvamClient.complete", _fail)
    settings = AppSettings(
        django_secret_key="test",
        sarvam_api_key="test-key",
        sql_use_templates=False,
        analytics_database_url=f"sqlite:///{db.as_posix()}",
    )
    result = ask("Who has scored the most runs?", settings=settings)
    assert result.status is QueryStatus.ERROR
    assert result.error_code == "SQL_GENERATION_FAILED"
    assert "empty content" in (result.message or "").lower()


def test_ask_returns_help_without_schema():
    settings = AppSettings(django_secret_key="test")
    result = ask("What can you do?", settings=settings)
    assert result.status is QueryStatus.OK
    assert result.route is Route.HELP
    assert result.message