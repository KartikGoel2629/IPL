"""SQL generation: L2 template first, optional Sarvam LLM."""

from __future__ import annotations

import re

from nl2sql.config import AppSettings
from nl2sql.contracts import SchemaContext, SqlCandidate
from nl2sql.l2_manifest import get_l2_spec
from nl2sql.llm.sarvam import SarvamClient, SarvamError


_SQL_FENCE = re.compile(r"```(?:sql)?\s*(.*?)```", re.IGNORECASE | re.DOTALL)


def generate_sql(
    question: str,
    context: SchemaContext,
    *,
    settings: AppSettings,
    repair_error: str | None = None,
    repair_attempt: int = 0,
) -> SqlCandidate:
    spec = get_l2_spec(context.l2)
    if (
        settings.sql_use_templates
        and repair_error is None
        and spec.template_sql
    ):
        return SqlCandidate(sql=spec.template_sql, source="template", repair_attempt=repair_attempt)

    if not settings.is_sarvam_configured:
        if spec.template_sql:
            return SqlCandidate(sql=spec.template_sql, source="template", repair_attempt=repair_attempt)
        msg = "No template SQL for this intent and SARVAM_API_KEY is not set."
        raise RuntimeError(msg)

    prompt = _build_prompt(question, context, repair_error=repair_error)
    client = SarvamClient(settings)
    raw = client.complete(
        messages=[
            {"role": "system", "content": _SYSTEM},
            {"role": "user", "content": prompt},
        ],
        temperature=0.0,
        max_tokens=settings.sarvam_max_tokens_sql,
    )
    sql = _extract_sql(raw.text)
    return SqlCandidate(
        sql=sql,
        source="sarvam",
        model=settings.sarvam_model,
        repair_attempt=repair_attempt,
        prompt_tokens=raw.prompt_tokens,
        completion_tokens=raw.completion_tokens,
    )


def _build_prompt(question: str, context: SchemaContext, *, repair_error: str | None) -> str:
    lines = [
        f"Question: {question}",
        f"Domain: {context.domain.value}",
        f"Intent (L2): {context.l2.value}",
        "Allowed tables and columns:",
    ]
    for table in context.tables:
        cols = ", ".join(context.columns_by_table.get(table, []))
        lines.append(f"  - {table}({cols})")
    if context.glossary:
        lines.append("Glossary:")
        lines.extend(f"  - {g}" for g in context.glossary)
    if context.hints:
        lines.append("Hints:")
        lines.extend(f"  - {h}" for h in context.hints)
    if repair_error:
        lines.append(f"Previous SQL failed: {repair_error}")
        lines.append("Return a corrected single SELECT using only allowed tables.")
    lines.append("Return one MySQL SELECT only, no commentary.")
    return "\n".join(lines)


_SYSTEM = (
    "You write read-only MySQL SELECT queries for IPL analytics. "
    "Use only listed tables and columns. Add ORDER BY and LIMIT when ranking. "
    "Follow manifest hints exactly; do not invent filter values that are not in the question."
)


def _extract_sql(text: str) -> str:
    match = _SQL_FENCE.search(text)
    if match:
        return match.group(1).strip()
    return text.strip()