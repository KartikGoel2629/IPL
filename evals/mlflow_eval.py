"""MLflow GenAI logging for one offline eval run. Not used on the request path."""

from __future__ import annotations

from typing import Any

from nl2sql.config import AppSettings

from evals.scoring import route_matches, summary_numbers_are_in_rows


def log_genai_run(
    records: list[dict[str, Any]],
    aggregates: dict[str, float | int],
    *,
    settings: AppSettings,
    repair_attempts: int,
) -> str:
    import mlflow
    from mlflow.entities import Feedback
    from mlflow.genai.scorers import scorer

    @scorer
    def route_match(*, outputs: dict[str, Any], expectations: dict[str, Any]) -> Feedback:
        actual = outputs.get("route")
        expected = expectations.get("expected_route")
        return Feedback(
            value=route_matches(str(actual) if actual else None, expected),
            rationale=f"route={actual}; expected={expected}",
        )

    @scorer
    def summary_faithfulness(*, outputs: dict[str, Any]) -> Feedback:
        ok, reason = summary_numbers_are_in_rows(outputs.get("summary"), outputs.get("rows") or [])
        return Feedback(value=ok, rationale=reason)

    @scorer
    def execution_match(*, outputs: dict[str, Any], expectations: dict[str, Any]) -> Feedback:
        if not expectations.get("gold_sql"):
            return Feedback(value="skipped", rationale="No gold SQL on this question.")
        return Feedback(
            value=bool(outputs.get("execution_ok")),
            rationale="Compared pipeline rows to rows from the gold SQL.",
        )

    dataset = [_mlflow_row(record) for record in records if not record.get("skipped")]
    mlflow.set_tracking_uri(settings.mlflow_tracking_uri)
    mlflow.set_experiment(settings.mlflow_experiment)
    with mlflow.start_run(run_name=f"repair-{repair_attempts}"):
        mlflow.log_params(
            {
                "repair_attempts": repair_attempts,
                "sql_use_templates": settings.sql_use_templates,
                "model": settings.sarvam_model,
                "split_questions": len(dataset),
            }
        )
        numeric = {key: float(value) for key, value in aggregates.items()}
        mlflow.log_metrics(numeric)
        mlflow.log_dict({"records": records}, "per_question.json")
        if dataset:
            mlflow.genai.evaluate(
                data=dataset,
                scorers=[route_match, summary_faithfulness, execution_match],
            )
        run = mlflow.active_run()
        return run.info.run_id if run is not None else ""


def _mlflow_row(record: dict[str, Any]) -> dict[str, Any]:
    return {
        "inputs": {"question": record["question"]},
        "outputs": {
            "route": record.get("route"),
            "status": record.get("status"),
            "summary": record.get("summary") or "",
            "rows": record.get("rows") or [],
            "execution_ok": bool(record.get("execution_ok")),
        },
        "expectations": {
            "expected_route": record.get("expected_route"),
            "gold_sql": record.get("gold_sql") or "",
        },
    }
