"""Load IPL Updated Dataset.xlsx into a SQLite analytics DB for local MVP."""

from __future__ import annotations

import argparse
import sqlite3
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from nl2sql.excel_columns import excel_header_to_sql
from nl2sql.l2_manifest import all_manifest_tables

DEFAULT_XLSX = ROOT / "IPL Updated Dataset.xlsx"
DEFAULT_DB = ROOT / "data" / "ipl_analytics.db"

# Logical SQL table name -> workbook sheet (must match l2_manifest primary tables).
SHEET_BY_TABLE: dict[str, str] = {
    "series_results": "Series results",
    "matches": "Match Results by Season",
    "team_result_summary": "Result Summary",
    "team_innings_high": "Highest Totals",
    "team_innings_low": "Lowest Totals",
    "match_margins_large": "Largest Victories",
    "match_margins_small": "Smallest Victories",
    "batting_career": "Most runs",
    "batting_career_avg": "Highest Averages",
    "batting_career_ducks": "Most Ducks",
    "batting_innings_high": "High Scores",
    "batting_innings_hundreds": "List of 100s",
    "batting_innings_sixes": "Most 6s in an Inning",
    "batting_innings_sr": "Highest Strike Rate in Inning",
    "batting_series": "Most Runs in a Series",
    "bowling_career": "Best Averages",
    "bowling_career_econ": "Best Economy Rates",
    "bowling_figures": "Best Bowling Figures in Inning",
    "bowling_innings": "Bowling Innings",
    "bowling_innings_sr": "Best Strike Rate in an Innings",
    "bowling_series": "Most Wickets in a series",
    "partnerships": "Partnerships",
    "partnerships_by_wicket": "Highest partnership by Wicket",
    "captains": "Most Matches by Captain",
    "fielding_career": "Most Catches",
    "fielding_innings": "Most Catches in an Inning",
    "fielding_series": "Most catches in a series",
    "keeping_career": "Most Dismissals",
    "keeping_innings": "Most Disissals in an Inning",
    "keeping_series": "Most dismissals in a series",
    "appearances": "Most Matches",
    "umpires": "Most matches as an Umpire",
}

# Applied after excel_header_to_sql (broken or duplicate Excel headers).
COLUMN_RENAMES: dict[str, dict[str, str]] = {
    "matches": {
        "team_3": "winner",
        "team_4": "margin",
        "team_5": "ground",
        "team_6": "match_date",
    },
    "umpires": {"umpire_1": "matches"},
}


def _frame_for_table(table: str, sheet: str, xlsx: Path) -> pd.DataFrame:
    df = pd.read_excel(xlsx, sheet_name=sheet, engine="openpyxl")
    df = df.dropna(how="all")
    rename = {col: excel_header_to_sql(col) for col in df.columns}
    df = df.rename(columns=rename)
    extra = COLUMN_RENAMES.get(table, {})
    if extra:
        df = df.rename(columns=extra)
    return df


def _sql_type(series: pd.Series) -> str:
    if pd.api.types.is_integer_dtype(series):
        return "INTEGER"
    if pd.api.types.is_float_dtype(series):
        return "REAL"
    return "TEXT"


def load_database(
    *,
    xlsx: Path,
    db_path: Path,
    tables: frozenset[str] | None = None,
) -> dict[str, int]:
    if not xlsx.is_file():
        raise FileNotFoundError(xlsx)

    wanted = set(tables) if tables is not None else set(SHEET_BY_TABLE.keys())
    missing_manifest = wanted - set(SHEET_BY_TABLE)
    if missing_manifest:
        msg = f"No sheet mapping for tables: {sorted(missing_manifest)}"
        raise ValueError(msg)

    db_path.parent.mkdir(parents=True, exist_ok=True)
    if db_path.exists():
        db_path.unlink()

    counts: dict[str, int] = {}
    conn = sqlite3.connect(db_path)
    try:
        for table in sorted(wanted):
            sheet = SHEET_BY_TABLE[table]
            df = _frame_for_table(table, sheet, xlsx)
            for col in df.columns:
                series = df[col]
                if pd.api.types.is_datetime64_any_dtype(series):
                    df[col] = series.map(
                        lambda v: None if pd.isna(v) else v.isoformat()[:10]
                    )
                elif series.dtype == object or pd.api.types.is_string_dtype(series):
                    df[col] = series.map(
                        lambda v: None if pd.isna(v) else str(v).strip()
                    )
            df = df.where(pd.notna(df), None)
            col_defs = ", ".join(f'"{c}" {_sql_type(df[c])}' for c in df.columns)
            conn.execute(f'CREATE TABLE "{table}" ({col_defs})')
            placeholders = ", ".join("?" for _ in df.columns)
            column_list = ", ".join(f'"{c}"' for c in df.columns)
            insert_sql = f'INSERT INTO "{table}" ({column_list}) VALUES ({placeholders})'
            rows = [tuple(row) for row in df.itertuples(index=False, name=None)]
            conn.executemany(insert_sql, rows)
            counts[table] = len(rows)
        conn.commit()
    finally:
        conn.close()
    return counts


def main() -> None:
    parser = argparse.ArgumentParser(description="Build SQLite analytics DB from IPL workbook.")
    parser.add_argument("--xlsx", type=Path, default=DEFAULT_XLSX)
    parser.add_argument("--output", type=Path, default=DEFAULT_DB)
    parser.add_argument(
        "--manifest-only",
        action="store_true",
        help="Load only tables referenced in l2_manifest.",
    )
    args = parser.parse_args()

    tables = frozenset(all_manifest_tables()) if args.manifest_only else None
    counts = load_database(xlsx=args.xlsx, db_path=args.output, tables=tables)
    url = args.output.resolve().as_posix()
    print(f"Wrote {args.output} ({sum(counts.values())} total rows across {len(counts)} tables)")
    for name, n in sorted(counts.items()):
        print(f"  {name}: {n}")
    print()
    print("Set in .env:")
    print(f"ANALYTICS_DATABASE_URL=sqlite:///{url}")
    print("DATA_SEASONS=2008-2025")
    print("DATA_AS_OF=IPL Updated Dataset")


if __name__ == "__main__":
    main()