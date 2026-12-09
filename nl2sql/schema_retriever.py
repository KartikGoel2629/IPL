"""Build SchemaContext from L1/L2 (schema pruning)."""

from __future__ import annotations

from nl2sql.contracts import RouteDecision, SchemaContext
from nl2sql.glossary import glossary_lines
from nl2sql.l2_manifest import get_l2_spec


def build_schema_context(decision: RouteDecision) -> SchemaContext:
    if decision.l2 is None or decision.domain is None:
        msg = "SQL route requires domain and l2"
        raise ValueError(msg)

    spec = get_l2_spec(decision.l2)
    tables = [spec.primary_table]
    columns_by_table = {spec.primary_table: list(spec.columns)}
    for table, columns in spec.extra_table_columns:
        tables.append(table)
        columns_by_table[table] = list(columns)

    glossary = glossary_lines(spec.glossary_keys)
    if spec.user_synonyms:
        glossary.append("Users may say: " + ", ".join(spec.user_synonyms))

    hints = list(spec.hints)
    if spec.meaning:
        hints.insert(0, spec.meaning)
    if spec.rank_column:
        direction = "DESC" if spec.rank_descending else "ASC"
        hints.append(f"Default ranking: ORDER BY {spec.rank_column} {direction}.")
    if spec.forbidden_tables:
        hints.append("Do not use tables: " + ", ".join(spec.forbidden_tables) + ".")

    return SchemaContext(
        domain=decision.domain,
        l2=decision.l2,
        tables=tables,
        columns_by_table=columns_by_table,
        hints=hints,
        glossary=glossary,
        allowed_tables=tables,
    )
