"""DeepEval metrics for query results. Scoring is deterministic; no judge model."""

from __future__ import annotations

import json
import os
from typing import Any

os.environ.setdefault("DEEPEVAL_TELEMETRY_OPT_OUT", "YES")

from deepeval.metrics import BaseMetric
from deepeval.test_case import LLMTestCase

from evals.scoring import route_matches, summary_numbers_are_in_rows


class SummaryFaithfulnessMetric(BaseMetric):
    """Pass only when every number in the summary is present in the result rows."""

    def __init__(self, threshold: float = 1.0) -> None:
        self.threshold = threshold
        self.score = 0.0
        self.success = False
        self.reason = ""
        self.evaluation_model = "deterministic"
        self.async_mode = False
        self.strict_mode = True
        self.include_reason = True

    def measure(self, test_case: LLMTestCase, *args: Any, **kwargs: Any) -> float:
        rows = _rows_from_case(test_case)
        ok, reason = summary_numbers_are_in_rows(test_case.actual_output, rows)
        self.score = 1.0 if ok else 0.0
        self.reason = reason
        self.success = self.score >= self.threshold
        return self.score

    async def a_measure(self, test_case: LLMTestCase, *args: Any, **kwargs: Any) -> float:
        return self.measure(test_case)

    def is_successful(self) -> bool:
        return bool(self.success)


class RouteMatchMetric(BaseMetric):
    """Pass when the pipeline route equals the gold expected route."""

    def __init__(self, threshold: float = 1.0) -> None:
        self.threshold = threshold
        self.score = 0.0
        self.success = False
        self.reason = ""
        self.evaluation_model = "deterministic"
        self.async_mode = False
        self.strict_mode = True
        self.include_reason = True

    def measure(self, test_case: LLMTestCase, *args: Any, **kwargs: Any) -> float:
        actual = _context_field(test_case, "route")
        expected = test_case.expected_output
        ok = route_matches(actual, expected)
        self.score = 1.0 if ok else 0.0
        self.reason = f"route={actual or 'missing'}; expected={expected or 'missing'}."
        self.success = self.score >= self.threshold
        return self.score

    async def a_measure(self, test_case: LLMTestCase, *args: Any, **kwargs: Any) -> float:
        return self.measure(test_case)

    def is_successful(self) -> bool:
        return bool(self.success)


def case_from_record(record: dict[str, Any]) -> LLMTestCase:
    rows = record.get("rows") or []
    return LLMTestCase(
        input=record["question"],
        actual_output=record.get("summary") or record.get("message") or "",
        expected_output=record.get("expected_route") or "",
        retrieval_context=[json.dumps(rows, default=str)],
        context=[json.dumps({"route": record.get("route") or ""})],
    )


def score_with_deepeval(records: list[dict[str, Any]]) -> dict[str, float]:
    if not records:
        return {"deepeval_summary_faithfulness": 0.0, "deepeval_route_match": 0.0}
    faith_scores: list[float] = []
    route_scores: list[float] = []
    for record in records:
        if record.get("skipped"):
            continue
        case = case_from_record(record)
        faith = SummaryFaithfulnessMetric()
        route = RouteMatchMetric()
        faith.measure(case)
        route.measure(case)
        faith_scores.append(faith.score)
        route_scores.append(route.score)
    return {
        "deepeval_summary_faithfulness": _mean(faith_scores),
        "deepeval_route_match": _mean(route_scores),
    }


def _rows_from_case(test_case: LLMTestCase) -> list[dict[str, Any]]:
    context = test_case.retrieval_context or []
    if not context:
        return []
    parsed = json.loads(context[0])
    if isinstance(parsed, list):
        return parsed
    return []


def _context_field(test_case: LLMTestCase, key: str) -> str:
    chunks = test_case.context or []
    if not chunks:
        return ""
    parsed = json.loads(chunks[0])
    if isinstance(parsed, dict):
        return str(parsed.get(key) or "")
    return ""


def _mean(values: list[float]) -> float:
    if not values:
        return 0.0
    return round(sum(values) / len(values), 4)
