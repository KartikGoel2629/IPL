"""Schema catalog: manifest tables plus optional analytics DB probe."""

from __future__ import annotations

import sqlite3
from pathlib import Path
from urllib.parse import unquote, urlparse

from nl2sql.config import AppSettings, get_app_settings
from nl2sql.contracts import Coverage, L2Intent
from nl2sql.l2_manifest import all_manifest_tables, get_l2_spec, spec_table_names


class SchemaCatalog:
    def __init__(
        self,
        *,
        tables: tuple[str, ...] = (),
        seasons: str,
        as_of: str,
        analytics_ready: bool = False,
    ) -> None:
        self._tables = tables
        self._seasons = seasons
        self._as_of = as_of
        self._analytics_ready = analytics_ready

    @classmethod
    def from_settings(cls, settings: AppSettings | None = None) -> SchemaCatalog:
        resolved = settings or get_app_settings()
        manifest_tables = tuple(sorted(all_manifest_tables()))
        as_of = resolved.data_as_of
        if manifest_tables and as_of == "schema pending":
            as_of = "IPL workbook (local SQLite)"
        analytics_ready = _analytics_db_ready(resolved, manifest_tables)
        return cls(
            tables=manifest_tables,
            seasons=resolved.data_seasons,
            as_of=as_of,
            analytics_ready=analytics_ready,
        )

    @property
    def is_loaded(self) -> bool:
        return self._analytics_ready

    @property
    def table_names(self) -> frozenset[str]:
        return frozenset(self._tables)

    def coverage(self) -> Coverage:
        return Coverage(
            seasons=self._seasons,
            as_of=self._as_of,
            tables=list(self._tables),
            schema_ready=self.is_loaded,
        )


def _analytics_db_ready(settings: AppSettings, required_tables: tuple[str, ...]) -> bool:
    url = settings.analytics_database_url.strip()
    if not url:
        url = default_analytics_sqlite_url()
    if not url:
        return False
    parsed = urlparse(url)
    if parsed.scheme.lower() not in {"sqlite", "file"}:
        # MySQL etc.: configured URL counts as ready for MVP (execution layer validates).
        return True
    path = unquote(parsed.path or "")
    if path.startswith("/") and len(path) > 2 and path[2] == ":":
        path = path[1:]
    db_path = Path(path)
    if not db_path.is_file():
        return False
    try:
        conn = sqlite3.connect(str(db_path))
        try:
            cur = conn.execute(
                "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'"
            )
            existing = {row[0] for row in cur.fetchall()}
            if "batting_career" in required_tables:
                probe = ("batting_career",)
            else:
                probe = required_tables[:1] if required_tables else ()
            if probe and probe[0] not in existing:
                return False
            if probe:
                row = conn.execute(f'SELECT COUNT(*) FROM "{probe[0]}"').fetchone()
                return bool(row and row[0] > 0)
            return bool(existing)
        finally:
            conn.close()
    except sqlite3.Error:
        return False


def default_analytics_sqlite_url() -> str:
    root = Path(__file__).resolve().parents[1]
    db = root / "data" / "ipl_analytics.db"
    if db.is_file():
        return f"sqlite:///{db.resolve().as_posix()}"
    return ""


def resolve_analytics_database_url(settings: AppSettings) -> str:
    configured = settings.analytics_database_url.strip()
    if configured:
        return configured
    return default_analytics_sqlite_url()


def missing_analytics_tables(settings: AppSettings, needed: tuple[str, ...]) -> tuple[str, ...]:
    """Tables required for this L2 that are absent from the SQLite analytics DB."""
    existing = _sqlite_table_names(settings)
    if existing is None:
        return ()
    return tuple(name for name in needed if name not in existing)


def missing_tables_for_l2(settings: AppSettings, l2: L2Intent) -> tuple[str, ...]:
    spec = get_l2_spec(l2)
    return missing_analytics_tables(settings, spec_table_names(spec))


def _sqlite_table_names(settings: AppSettings) -> set[str] | None:
    url = resolve_analytics_database_url(settings)
    if not url:
        return None
    parsed = urlparse(url)
    if parsed.scheme.lower() not in {"sqlite", "file"}:
        return None
    path = unquote(parsed.path or "")
    if path.startswith("/") and len(path) > 2 and path[2] == ":":
        path = path[1:]
    db_path = Path(path)
    if not db_path.is_file():
        return None
    try:
        conn = sqlite3.connect(str(db_path))
        try:
            cur = conn.execute(
                "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'"
            )
            return {row[0] for row in cur.fetchall()}
        finally:
            conn.close()
    except sqlite3.Error:
        return None