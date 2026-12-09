from __future__ import annotations

from evals.harness import load_gold
from evals.scoring import aggregate, summary_numbers_are_in_rows
from nl2sql.intent_router import route_question


def test_gold_routes_match_the_router_for_non_sql_questions():
    for item in load_gold(split="all"):
        if item.get("gold_sql"):
            continue
        decision = route_question(item["question"])
        assert decision.route.value == item["expected_route"]


def test_summary_faithfulness_rejects_a_number_missing_from_rows():
    ok, reason = summary_numbers_are_in_rows("Top row: runs=9999.", [{"player": "A", "runs": 12}])
    assert ok is False
    assert "9999" in reason


def test_summary_faithfulness_accepts_numbers_copied_from_rows():
    ok, _reason = summary_numbers_are_in_rows(
        "Top row: player=A, runs=12.",
        [{"player": "A", "runs": 12}],
    )
    assert ok is True


def test_execution_accuracy_ignores_questions_without_gold_sql():
    metrics = aggregate(
        [
            {"route_ok": True, "status_ok": True, "faithful": True, "valid_sql": False, "latency_ms": 10},
            {
                "gold_sql": "SELECT 1",
                "execution_ok": False,
                "route_ok": True,
                "expected_route": "SQL_QUERY",
                "valid_sql": False,
                "faithful": True,
                "latency_ms": 20,
            },
        ]
    )
    assert metrics["execution_questions"] == 1
    assert metrics["execution_accuracy"] == 0.0
    assert metrics["questions"] == 2
