from __future__ import annotations

import json
import logging

from django.http import HttpRequest, JsonResponse
from django.views.decorators.http import require_GET, require_POST
from pydantic import ValidationError

from apps.api.models import QueryFeedback, QueryLog
from apps.api.rate_limit import is_rate_limited
from nl2sql.config import get_app_settings
from nl2sql.contracts import FeedbackRequest, QueryRequest
from nl2sql.mlflow_live import trace_live_query
from nl2sql.pipeline import ask
from nl2sql.schema_catalog import SchemaCatalog

logger = logging.getLogger(__name__)


def _error(code: str, message: str, status: int) -> JsonResponse:
    return JsonResponse({"error": {"code": code, "message": message}}, status=status)


def _read_json(request: HttpRequest) -> dict:
    if not request.body:
        return {}
    return json.loads(request.body.decode("utf-8"))


@require_POST
def query(request: HttpRequest) -> JsonResponse:
    settings = get_app_settings()
    if is_rate_limited(request, limit=settings.rate_limit_per_minute):
        return _error("RATE_LIMITED", "Too many questions. Wait a minute and try again.", 429)

    try:
        payload = QueryRequest.model_validate(_read_json(request))
    except (json.JSONDecodeError, UnicodeDecodeError):
        return _error("INVALID_JSON", "Request body must be JSON.", 400)
    except ValidationError:
        return _error(
            "VALIDATION_ERROR",
            f"Provide a question of 1–{settings.max_question_chars} characters.",
            400,
        )

    result = trace_live_query(
        payload.question,
        settings,
        lambda: ask(payload.question, settings=settings),
    )
    QueryLog.objects.create(
        request_id=result.request_id,
        question=payload.question.strip(),
        status=result.status.value,
        route=result.route.value if result.route else "",
        domain=result.domain.value if result.domain else "",
        error_code=result.error_code or "",
        latency_ms=result.latency_ms,
        outcome=result.outcome.value if result.outcome else "",
        l2=result.l2.value if result.l2 else "",
        sql_source=result.sql_source or "",
        repair_attempt=result.repair_attempt,
        prompt_tokens=result.prompt_tokens,
        completion_tokens=result.completion_tokens,
        confidence=result.confidence,
        tables=",".join(result.tables),
    )
    logger.info(
        "query_handled",
        extra={
            "request_id": result.request_id,
            "outcome": result.outcome.value if result.outcome else "",
            "status": result.status.value,
            "route": result.route.value if result.route else "",
            "l2": result.l2.value if result.l2 else "",
            "tables": ",".join(result.tables),
            "repair_attempt": result.repair_attempt,
            "prompt_tokens": result.prompt_tokens,
            "completion_tokens": result.completion_tokens,
            "latency_ms": result.latency_ms,
        },
    )
    return JsonResponse(result.model_dump(mode="json"))


@require_GET
def health(request: HttpRequest) -> JsonResponse:
    settings = get_app_settings()
    catalog = SchemaCatalog.from_settings(settings)
    return JsonResponse(
        {
            "status": "ok",
            "django": True,
            "sarvam_configured": settings.is_sarvam_configured,
            "analytics_configured": settings.is_analytics_configured,
            "schema_ready": catalog.is_loaded,
        }
    )


@require_GET
def coverage(request: HttpRequest) -> JsonResponse:
    catalog = SchemaCatalog.from_settings()
    return JsonResponse(catalog.coverage().model_dump(mode="json"))


@require_POST
def feedback(request: HttpRequest) -> JsonResponse:
    try:
        payload = FeedbackRequest.model_validate(_read_json(request))
    except (json.JSONDecodeError, UnicodeDecodeError, ValidationError):
        return _error("VALIDATION_ERROR", "Send request_id and rating of up or down.", 400)

    if not QueryLog.objects.filter(request_id=payload.request_id).exists():
        return _error("NOT_FOUND", "Unknown request_id.", 404)

    QueryFeedback.objects.update_or_create(
        request_id=payload.request_id,
        defaults={"rating": payload.rating},
    )
    return JsonResponse({"request_id": payload.request_id, "rating": payload.rating})
