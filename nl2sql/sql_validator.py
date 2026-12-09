"""sqlglot SELECT-only validator. The LLM never reaches the database without this."""

from __future__ import annotations

import sqlglot
from sqlglot import exp
from sqlglot.errors import ParseError

from nl2sql.contracts import ValidationResult

_BLOCKED_FUNCTIONS = frozenset(
    {
        "LOAD_FILE",
        "SLEEP",
        "BENCHMARK",
        "INTO OUTFILE",
    }
)


def validate_select(
    sql: str,
    *,
    allowed_tables: frozenset[str],
    max_rows: int,
) -> ValidationResult:
    stripped = sql.strip().rstrip(";")
    if not stripped:
        return ValidationResult(ok=False, reasons=["Empty SQL."])
    if ";" in stripped:
        return ValidationResult(ok=False, reasons=["Multiple statements are not allowed."])

    try:
        parsed = sqlglot.parse_one(stripped, dialect="mysql")
    except ParseError as error:
        return ValidationResult(ok=False, reasons=[f"Could not parse SQL: {error}"])

    if not isinstance(parsed, exp.Select):
        return ValidationResult(ok=False, reasons=["Only a single SELECT is allowed."])

    reasons: list[str] = []
    tables = {table.name.lower() for table in parsed.find_all(exp.Table) if table.name}
    unknown = sorted(tables - {name.lower() for name in allowed_tables})
    if unknown:
        reasons.append(f"Tables not on the allowlist: {', '.join(unknown)}.")
    if not tables:
        reasons.append("Query does not reference an allowed table.")

    sql_upper = stripped.upper()
    for blocked in _BLOCKED_FUNCTIONS:
        if blocked in sql_upper:
            reasons.append(f"Blocked function or clause: {blocked}.")

    if reasons:
        return ValidationResult(ok=False, reasons=reasons)

    limited = _force_limit(parsed, max_rows)
    return ValidationResult(ok=True, final_sql=limited.sql(dialect="mysql"))


def _force_limit(select: exp.Select, max_rows: int) -> exp.Select:
    existing = select.args.get("limit")
    if existing is None:
        return select.limit(max_rows)
    try:
        value = int(existing.expression.this)
    except (TypeError, ValueError, AttributeError):
        return select.limit(max_rows)
    if value > max_rows or value < 1:
        return select.limit(max_rows)
    return select
