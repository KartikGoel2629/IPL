"""Summary text derived only from result rows."""

from __future__ import annotations

from typing import Any


def build_summary(
    rows: list[dict[str, Any]],
    columns: list[str],
    *,
    question: str,
) -> str | None:
    if not rows or not columns:
        return None
    first = rows[0]
    if len(columns) == 1:
        col = columns[0]
        return f"Top result for your question: {first.get(col)!s} ({col})."

    parts: list[str] = []
    for col in columns[:4]:
        if col in first and first[col] is not None:
            parts.append(f"{col}={first[col]!s}")
    joined = ", ".join(parts)
    return f"Top row: {joined}." if joined else None