from __future__ import annotations

from nl2sql.contracts import L2Intent
from nl2sql.l2_manifest import get_l2_spec, iter_l2_specs, spec_table_names
from nl2sql.sql_validator import validate_select


def test_rate_templates_include_a_minimum_qualification():
    assert "runs >= 500" in (get_l2_spec(L2Intent.BATTING_CAREER_RATES).template_sql or "")
    assert "wkts >= 50" in (get_l2_spec(L2Intent.BOWLING_CAREER_RATES).template_sql or "")
    assert "overs >= 50" in (get_l2_spec(L2Intent.BOWLING_CAREER_ECONOMY).template_sql or "")
    assert "balls >= 10" in (get_l2_spec(L2Intent.BATTING_INNINGS_STRIKE_RATE).template_sql or "")
    assert "overs >= 2" in (get_l2_spec(L2Intent.BOWLING_INNINGS_STRIKE_RATE).template_sql or "")


def test_every_template_sql_is_a_single_allowed_select():
    checked = 0
    for spec in iter_l2_specs():
        if not spec.template_sql:
            continue
        result = validate_select(
            spec.template_sql,
            allowed_tables=frozenset(spec_table_names(spec)),
            max_rows=100,
        )
        assert result.ok, (spec.l2, result.reasons)
        assert result.final_sql is not None
        assert "LIMIT" in result.final_sql.upper()
        checked += 1
    assert checked > 10
