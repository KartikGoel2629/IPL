"""Log each live API question as an MLflow trace. Failures never change the answer."""

from __future__ import annotations

import logging

from nl2sql.config import AppSettings
from nl2sql.contracts import QueryResponse

logger = logging.getLogger(__name__)

_configured_for: str | None = None


def trace_live_query(question: str, settings: AppSettings, run):
    """Run `run()` inside one MLflow span. If tracing is unavailable, just run it."""
    if not settings.mlflow_trace_live_queries:
        return run()
    try:
        import mlflow
        from mlflow.entities import SpanType

        _ensure_experiment(mlflow, settings)
        span_cm = mlflow.start_span(name="ipl_query", span_type=SpanType.CHAIN)
    except Exception:
        logger.warning("mlflow_live_trace_failed", exc_info=True)
        return run()

    with span_cm as span:
        span.set_inputs({"question": question})
        result = run()
        if isinstance(result, QueryResponse):
            try:
                span.set_outputs(_trace_output(result))
                mlflow.update_current_trace(
                    client_request_id=result.request_id,
                    request_preview=question[:300],
                    response_preview=(result.summary or result.message or result.status.value)[:300],
                    tags={
                        "outcome": result.outcome.value if result.outcome else "",
                        "route": result.route.value if result.route else "",
                        "l2": result.l2.value if result.l2 else "",
                        "status": result.status.value,
                    },
                )
            except Exception:
                logger.warning("mlflow_live_trace_output_failed", exc_info=True)
        return result


def _ensure_experiment(mlflow, settings: AppSettings) -> None:
    global _configured_for
    key = f"{settings.mlflow_tracking_uri}|{settings.mlflow_experiment}"
    if _configured_for == key:
        return
    mlflow.set_tracking_uri(settings.mlflow_tracking_uri)
    mlflow.set_experiment(settings.mlflow_experiment)
    _configured_for = key


def _trace_output(result: QueryResponse) -> dict:
    return {
        "request_id": result.request_id,
        "status": result.status.value,
        "outcome": result.outcome.value if result.outcome else None,
        "route": result.route.value if result.route else None,
        "l2": result.l2.value if result.l2 else None,
        "sql": result.sql,
        "summary": result.summary,
        "message": result.message,
        "row_count": result.row_count,
        "rows": result.rows,
        "latency_ms": result.latency_ms,
        "prompt_tokens": result.prompt_tokens,
        "completion_tokens": result.completion_tokens,
        "tables": result.tables,
        "error_code": result.error_code,
    }
