from __future__ import annotations

import json

import pytest
from django.test import Client
from django.urls import reverse


@pytest.fixture
def client() -> Client:
    return Client()


def test_health_returns_ok(client: Client):
    response = client.get(reverse("api-health"))
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok"
    assert body["schema_ready"] is True


def test_coverage_reports_schema_not_ready(client: Client):
    response = client.get(reverse("api-coverage"))
    assert response.status_code == 200
    assert response.json()["schema_ready"] is True


def test_query_rejects_empty_body(client: Client):
    response = client.post(
        reverse("api-query"),
        data="{}",
        content_type="application/json",
    )
    assert response.status_code == 400
    assert response.json()["error"]["code"] == "VALIDATION_ERROR"


@pytest.mark.django_db
def test_query_help_returns_ok_payload(client: Client):
    response = client.post(
        reverse("api-query"),
        data=json.dumps({"question": "What can you do?"}),
        content_type="application/json",
    )
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok"
    assert body["route"] == "HELP"
    assert body["outcome"] == "success"
    assert body["request_id"]


@pytest.mark.django_db
def test_query_sql_returns_rows_when_sqlite_loaded(client: Client, monkeypatch):
    from pathlib import Path

    from nl2sql.config import AppSettings

    if not Path(__file__).resolve().parents[1].joinpath("data", "ipl_analytics.db").is_file():
        pytest.skip("run scripts/load_analytics_sqlite.py first")

    def _settings() -> AppSettings:
        return AppSettings(
            django_secret_key="test",
            django_debug=True,
            sarvam_api_key="",
            sql_use_templates=True,
        )

    monkeypatch.setattr("apps.api.views.get_app_settings", _settings)
    response = client.post(
        reverse("api-query"),
        data=json.dumps({"question": "Who has scored the most runs?"}),
        content_type="application/json",
    )
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok"
    assert body["rows"]
    assert body["sql"]
    assert "batting_career" in body["sql"]


def test_home_renders_ipl_shell(client: Client):
    response = client.get(reverse("home"))
    assert response.status_code == 200
    assert b"IPL Insight" in response.content
    assert b"Ask the records" in response.content
