from __future__ import annotations

from nl2sql.config import AppSettings
from nl2sql.contracts import Domain, L2Intent, Route, RouteDecision, SchemaContext
from nl2sql.schema_retriever import build_schema_context
from nl2sql.sql_generator import generate_sql


def test_generate_sql_uses_template_when_flag_enabled():
    decision = RouteDecision(
        route=Route.SQL_QUERY,
        domain=Domain.BATTING_CAREER,
        l2=L2Intent.BATTING_CAREER_VOLUME,
    )
    context = build_schema_context(decision)
    settings = AppSettings(django_secret_key="test", sql_use_templates=True)
    candidate = generate_sql("Who has scored the most runs?", context, settings=settings)
    assert candidate.source == "template"
    assert "batting_career" in candidate.sql


def test_generate_sql_prefers_llm_path_when_templates_disabled_without_key():
    decision = RouteDecision(
        route=Route.SQL_QUERY,
        domain=Domain.BATTING_CAREER,
        l2=L2Intent.BATTING_CAREER_VOLUME,
    )
    context = build_schema_context(decision)
    settings = AppSettings(
        django_secret_key="test",
        sarvam_api_key="",
        sql_use_templates=False,
    )
    candidate = generate_sql("Who has scored the most runs?", context, settings=settings)
    assert candidate.source == "template"