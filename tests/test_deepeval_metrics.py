from __future__ import annotations

from deepeval.test_case import LLMTestCase

from evals.deepeval_metrics import RouteMatchMetric, SummaryFaithfulnessMetric


def test_deepeval_faithfulness_fails_when_summary_invents_a_number():
    metric = SummaryFaithfulnessMetric()
    case = LLMTestCase(
        input="Who has the most runs?",
        actual_output="Top row: runs=9999.",
        expected_output="SQL_QUERY",
        retrieval_context=['[{"player": "A", "runs": 12}]'],
    )
    metric.measure(case)
    assert metric.score == 0.0
    assert metric.is_successful() is False


def test_deepeval_route_metric_matches_expected_route():
    metric = RouteMatchMetric()
    case = LLMTestCase(
        input="Who will win IPL 2026?",
        actual_output="That is a prediction.",
        expected_output="OUT_OF_SCOPE",
        context=['{"route": "OUT_OF_SCOPE"}'],
        retrieval_context=["[]"],
    )
    metric.measure(case)
    assert metric.score == 1.0
    assert metric.is_successful() is True
