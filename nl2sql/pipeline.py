"""Single orchestration entry: ask() and run_pipeline() for API + eval."""

from __future__ import annotations

import logging
import time
import uuid

from nl2sql.answer_builder import build_summary
from nl2sql.config import AppSettings, get_app_settings
from nl2sql.contracts import (
    Coverage,
    ExecutionResult,
    GuardResult,
    Outcome,
    PipelineTrace,
    QueryResponse,
    QueryStatus,
    Route,
    RouteDecision,
    SqlCandidate,
    StageTimingsMs,
    ValidationResult,
)
from nl2sql.db_executor import execute_query
from nl2sql.input_guard import check_input
from nl2sql.intent_router import SCHEMA_PENDING_TEXT, SCHEMA_STALE_TEXT, route_question
from nl2sql.schema_catalog import SchemaCatalog, missing_tables_for_l2
from nl2sql.schema_retriever import build_schema_context
from nl2sql.llm.sarvam import SarvamError
from nl2sql.sql_generator import generate_sql
from nl2sql.sql_validator import validate_select

logger = logging.getLogger(__name__)


def ask(question: str, *, settings: AppSettings | None = None) -> QueryResponse:
    trace = run_pipeline(question, settings=settings)
    if trace.response is not None:
        return trace.response
    raise RuntimeError("Pipeline finished without a response")


def run_pipeline(
    question: str,
    *,
    settings: AppSettings | None = None,
    request_id: str | None = None,
) -> PipelineTrace:
    resolved = settings or get_app_settings()
    catalog = SchemaCatalog.from_settings(resolved)
    rid = request_id or uuid.uuid4().hex
    timings = StageTimingsMs()
    started = time.perf_counter()

    t0 = time.perf_counter()
    guard = check_input(question, max_chars=resolved.max_question_chars)
    guard_result = GuardResult(allowed=guard.allowed, reason=guard.reason)
    timings.guard = _elapsed_ms(t0)

    if not guard_result.allowed:
        response = _early_response(
            request_id=rid,
            status=QueryStatus.REFUSED,
            message=guard.reason,
            coverage=catalog.coverage(),
            started=started,
            timings=timings,
            error_code="INPUT_BLOCKED",
            outcome=Outcome.REFUSE,
        )
        return PipelineTrace(
            request_id=rid,
            question=question,
            guard=guard_result,
            route_decision=RouteDecision(route=Route.UNSAFE),
            response=response,
            timings_ms=timings,
        )

    t0 = time.perf_counter()
    decision = route_question(question)
    timings.route = _elapsed_ms(t0)

    if decision.route == Route.HELP:
        return _finish_non_sql(
            rid,
            question,
            guard_result,
            decision,
            catalog,
            started,
            timings,
            QueryStatus.OK,
            message=decision.refusal_text,
            outcome=Outcome.SUCCESS,
        )
    if decision.route == Route.CLARIFY:
        return _finish_non_sql(
            rid,
            question,
            guard_result,
            decision,
            catalog,
            started,
            timings,
            QueryStatus.CLARIFY,
            message=decision.clarification_text,
            outcome=Outcome.CLARIFY,
        )
    if decision.route in {Route.OUT_OF_SCOPE, Route.UNSAFE}:
        return _finish_non_sql(
            rid,
            question,
            guard_result,
            decision,
            catalog,
            started,
            timings,
            QueryStatus.REFUSED,
            message=decision.refusal_text,
            error_code=decision.route.value,
            outcome=Outcome.REFUSE,
        )

    if not catalog.is_loaded:
        return _finish_non_sql(
            rid,
            question,
            guard_result,
            decision,
            catalog,
            started,
            timings,
            QueryStatus.REFUSED,
            message=SCHEMA_PENDING_TEXT,
            error_code="SCHEMA_PENDING",
            outcome=Outcome.REFUSE,
        )

    if decision.l2 is not None:
        missing = missing_tables_for_l2(resolved, decision.l2)
        if missing:
            return _finish_non_sql(
                rid,
                question,
                guard_result,
                decision,
                catalog,
                started,
                timings,
                QueryStatus.REFUSED,
                message=SCHEMA_STALE_TEXT.format(tables=", ".join(missing)),
                error_code="SCHEMA_STALE",
                outcome=Outcome.REFUSE,
            )

    t0 = time.perf_counter()
    context = build_schema_context(decision)
    timings.schema_ms = _elapsed_ms(t0)

    candidate: SqlCandidate | None = None
    validation: ValidationResult | None = None
    execution: ExecutionResult | None = None
    repair_error: str | None = None

    generation_error: str | None = None
    max_repairs = resolved.sql_max_repair_attempts
    for attempt in range(max_repairs + 1):
        t_gen = time.perf_counter()
        try:
            candidate = generate_sql(
                question,
                context,
                settings=resolved,
                repair_error=repair_error,
                repair_attempt=attempt,
            )
        except SarvamError as exc:
            generation_error = str(exc)
            timings.generate_ms += _elapsed_ms(t_gen)
            logger.warning(
                "sql_generation_failed",
                extra={"request_id": rid, "reason": generation_error},
            )
            break
        except RuntimeError as exc:
            generation_error = str(exc)
            timings.generate_ms += _elapsed_ms(t_gen)
            logger.warning(
                "sql_generation_failed",
                extra={"request_id": rid, "reason": generation_error},
            )
            break
        timings.generate_ms += _elapsed_ms(t_gen)
        t_val = time.perf_counter()
        validation = validate_select(
            candidate.sql,
            allowed_tables=frozenset(context.allowed_tables),
            max_rows=resolved.max_result_rows,
        )
        timings.validate_ms += _elapsed_ms(t_val)
        if not validation.ok:
            if attempt < max_repairs:
                repair_error = "; ".join(validation.reasons)
                continue
            break
        if not resolved.is_analytics_configured:
            execution = None
            break
        t_exec = time.perf_counter()
        execution = execute_query(validation.final_sql or candidate.sql, settings=resolved)
        timings.execute_ms += _elapsed_ms(t_exec)
        if execution.error and attempt < max_repairs:
            repair_error = execution.error
            continue
        break

    t0 = time.perf_counter()
    summary = None
    status = QueryStatus.OK
    message: str | None = None
    error_code: str | None = None

    final_sql = validation.final_sql if validation and validation.ok else None
    sql_source = candidate.source if candidate else None

    if generation_error:
        status = QueryStatus.ERROR
        message = generation_error
        error_code = "SQL_GENERATION_FAILED"
    elif validation is None or not validation.ok:
        status = QueryStatus.ERROR
        message = "; ".join(validation.reasons) if validation else "Validation failed."
        error_code = "SQL_VALIDATION_FAILED"
    elif not resolved.is_analytics_configured:
        status = QueryStatus.OK
        message = (
            "SQL generated and validated. Set ANALYTICS_DATABASE_URL to execute "
            "and return rows."
        )
    elif execution and execution.error:
        status = QueryStatus.ERROR
        message = execution.error
        error_code = "SQL_EXECUTION_FAILED"
    elif execution and execution.rows:
        summary = build_summary(execution.rows, execution.columns, question=question)
    elif execution and not execution.error:
        message = "Query returned no rows."
        summary = "No matching rows in the database for this question."

    timings.summary_ms = _elapsed_ms(t0)

    repair_attempt = candidate.repair_attempt if candidate else 0
    outcome = _outcome(status, repair_attempt)
    latency_ms = int((time.perf_counter() - started) * 1000)
    response = QueryResponse(
        request_id=rid,
        status=status,
        route=decision.route,
        domain=decision.domain,
        l2=decision.l2,
        sql=final_sql,
        sql_source=sql_source,
        columns=execution.columns if execution else [],
        rows=execution.rows if execution else [],
        row_count=execution.row_count if execution else 0,
        truncated=execution.truncated if execution else False,
        summary=summary,
        message=message,
        coverage=catalog.coverage(),
        latency_ms=latency_ms,
        error_code=error_code,
        stage_timings_ms=timings,
        outcome=outcome,
        confidence=decision.confidence,
        repair_attempt=repair_attempt,
        prompt_tokens=candidate.prompt_tokens if candidate else 0,
        completion_tokens=candidate.completion_tokens if candidate else 0,
        tables=list(context.tables),
    )

    logger.info(
        "pipeline_complete",
        extra={
            "request_id": rid,
            "outcome": outcome.value,
            "status": status.value,
            "route": decision.route.value,
            "confidence": decision.confidence,
            "domain": decision.domain.value if decision.domain else "",
            "l2": decision.l2.value if decision.l2 else "",
            "tables": ",".join(context.tables),
            "sql_source": candidate.source if candidate else "",
            "repair_attempt": repair_attempt,
            "prompt_tokens": candidate.prompt_tokens if candidate else 0,
            "completion_tokens": candidate.completion_tokens if candidate else 0,
            "latency_ms": latency_ms,
            "guard_ms": timings.guard,
            "route_ms": timings.route,
            "schema_ms": timings.schema_ms,
            "generate_ms": timings.generate_ms,
            "validate_ms": timings.validate_ms,
            "execute_ms": timings.execute_ms,
            "summary_ms": timings.summary_ms,
        },
    )

    return PipelineTrace(
        request_id=rid,
        question=question,
        guard=guard_result,
        route_decision=decision,
        schema_context=context,
        sql_candidate=candidate,
        validation=validation,
        execution=execution,
        response=response,
        timings_ms=timings,
    )


def _finish_non_sql(
    rid: str,
    question: str,
    guard: GuardResult,
    decision,
    catalog: SchemaCatalog,
    started: float,
    timings: StageTimingsMs,
    status: QueryStatus,
    message: str | None,
    error_code: str | None = None,
    outcome: Outcome | None = None,
) -> PipelineTrace:
    latency_ms = int((time.perf_counter() - started) * 1000)
    response = QueryResponse(
        request_id=rid,
        status=status,
        route=decision.route,
        domain=decision.domain,
        l2=decision.l2,
        message=message,
        coverage=catalog.coverage(),
        latency_ms=latency_ms,
        error_code=error_code,
        stage_timings_ms=timings,
        outcome=outcome or _outcome(status, 0),
        confidence=decision.confidence,
    )
    logger.info(
        "pipeline_complete",
        extra={
            "request_id": rid,
            "outcome": (response.outcome.value if response.outcome else ""),
            "status": status.value,
            "route": decision.route.value,
            "confidence": decision.confidence,
            "l2": decision.l2.value if decision.l2 else "",
            "latency_ms": latency_ms,
        },
    )
    return PipelineTrace(
        request_id=rid,
        question=question,
        guard=guard,
        route_decision=decision,
        response=response,
        timings_ms=timings,
    )


def _early_response(
    *,
    request_id: str,
    status: QueryStatus,
    message: str | None,
    coverage: Coverage,
    started: float,
    timings: StageTimingsMs,
    error_code: str | None = None,
    outcome: Outcome | None = None,
) -> QueryResponse:
    return QueryResponse(
        request_id=request_id,
        status=status,
        message=message,
        coverage=coverage,
        latency_ms=int((time.perf_counter() - started) * 1000),
        error_code=error_code,
        stage_timings_ms=timings,
        outcome=outcome or _outcome(status, 0),
    )


def _outcome(status: QueryStatus, repair_attempt: int) -> Outcome:
    if status is QueryStatus.CLARIFY:
        return Outcome.CLARIFY
    if status is QueryStatus.REFUSED:
        return Outcome.REFUSE
    if status is QueryStatus.ERROR:
        return Outcome.ERROR
    if repair_attempt > 0:
        return Outcome.REPAIR
    return Outcome.SUCCESS


def _elapsed_ms(t0: float) -> int:
    return int((time.perf_counter() - t0) * 1000)