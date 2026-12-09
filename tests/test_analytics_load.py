from __future__ import annotations

from pathlib import Path

import pytest

from nl2sql.pipeline import ask


@pytest.mark.skipif(
    not Path(__file__).resolve().parents[1].joinpath("IPL Updated Dataset.xlsx").is_file(),
    reason="workbook not present",
)
def test_loaded_workbook_produces_most_runs_row():
    from scripts.load_analytics_sqlite import load_database

    root = Path(__file__).resolve().parents[1]
    db = root / "data" / "test_ipl_analytics.db"
    xlsx = root / "IPL Updated Dataset.xlsx"
    load_database(xlsx=xlsx, db_path=db, tables=frozenset({"batting_career"}))
    try:
        from nl2sql.config import AppSettings

        result = ask(
            "Who has scored the most runs?",
            settings=AppSettings(
                django_secret_key="test",
                analytics_database_url=f"sqlite:///{db.as_posix()}",
                sarvam_api_key="",
                sql_use_templates=True,
            ),
        )
        assert result.rows
        assert result.rows[0].get("runs") is not None
    finally:
        if db.is_file():
            db.unlink()