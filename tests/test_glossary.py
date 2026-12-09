from __future__ import annotations

from nl2sql.contracts import Domain, L2Intent, Route, RouteDecision
from nl2sql.glossary import normalize_question
from nl2sql.l2_manifest import get_l2_spec
from nl2sql.schema_retriever import build_schema_context


def test_normalize_question_maps_wicketkeeper_typos():
    assert "wicketkeeper" in normalize_question("wicet keeper dismissals")
    assert "wicketkeeper" in normalize_question("best WK")


def test_normalize_question_maps_catcher_and_titles():
    assert "catches" in normalize_question("best catcher")
    assert "titles" in normalize_question("most IPL trophies")


def test_every_l2_intent_has_manifest_spec():
    for l2 in L2Intent:
        spec = get_l2_spec(l2)
        assert spec.l2 is l2
        assert spec.primary_table
        assert spec.columns


def test_schema_context_includes_user_synonyms_for_keeping():
    context = build_schema_context(
        RouteDecision(
            route=Route.SQL_QUERY,
            domain=Domain.KEEPING,
            l2=L2Intent.KEEPING_DISMISSALS,
        )
    )
    assert context.tables == ["keeping_career"]
    assert any("wicketkeeper" in line for line in context.glossary)
    assert any("dismissed" in line.lower() for line in context.hints)
    assert any("fielding_career" in line for line in context.hints)
