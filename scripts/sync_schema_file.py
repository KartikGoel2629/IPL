"""Drop Schema File rows for tables whose workbook tabs were removed by ETL."""

from __future__ import annotations

import argparse
import re
import shutil
import sys
from difflib import get_close_matches
from pathlib import Path

import openpyxl

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_XLSX = ROOT / "IPL Updated Dataset.xlsx"
if not DEFAULT_XLSX.exists():
    DEFAULT_XLSX = ROOT / "IPL Dataset.xlsx"

# Normalized Schema File "Table Names" for deleted tabs (exact match on col A).
REMOVED_SCHEMA_TABLES: frozenset[str] = frozenset(
    {
        # trim_redundant_sheets + career top-100 drops
        "most 50s",
        "highest strike rates",
        "most 6s",
        "most wickets",
        "best bowling strike rate",
        "best bowling strike rates",
        "most four-wickets-in-an-innings",
        "most five-wickets-in-an-innings",
        # partnerships merge (source tabs)
        "highest partnerships by runs",
        "list of hundred partnerships",
        # bowling innings 11-col merge (source lists)
        "list of four-wickets-in-an-innings",
        "list of five-wickets-in-an-innings",
        "best economy rates in an innings",
        "most runs conceded in an innings",
    }
)

# Schema label -> actual sheet when names differ (merged or typo).
SCHEMA_TO_SHEET: dict[str, str] = {
    "match result by season": "Match Results by Season",
    "most runs": "Most runs",
    "best bowling average": "Best Averages",
    "best bowling figures in an inning": "Best Bowling Figures in Inning",
    "bowling innings records": "Bowling Innings",
    "partnerships": "Partnerships",
    "series results": "Series results",
    "best strike rates in an innings": "Best Strike Rate in an Innings",
    "highest strike rates in an inniog": "Highest Strike Rate in Inning",
    "most dismissals in an innings": "Most Disissals in an Inning",
    "most catches in an innings": "Most Catches in an Inning",
    "highest partnerships by wicket": "Highest partnership by Wicket",
    "most matches as captain": "Most Matches by Captain",
    "most matches as an umpire": "Most matches as an Umpire",
    "smallest victories": "Smallest Victories",
}


def _norm(s: object) -> str:
    if s is None:
        return ""
    return re.sub(r"\s+", " ", str(s).strip()).lower()


def _norm_key(s: object) -> str:
    return re.sub(r"[^a-z0-9]+", "", _norm(s))


def _schema_has_sheet(table_norm: str, table_key: str, sheet_keys: set[str]) -> bool:
    if table_norm in REMOVED_SCHEMA_TABLES:
        return False
    alias = SCHEMA_TO_SHEET.get(table_norm)
    if alias and _norm_key(alias) in sheet_keys:
        return True
    if table_key in sheet_keys:
        return True
    match = get_close_matches(table_key, list(sheet_keys), n=1, cutoff=0.72)
    return bool(match)


def sync_schema(path: Path, *, backup: bool = True) -> tuple[list[str], list[str]]:
    if not path.exists():
        raise FileNotFoundError(path)

    if backup:
        shutil.copy2(path, path.with_suffix(path.suffix + ".bak"))

    wb = openpyxl.load_workbook(path)
    if "Schema File" not in wb.sheetnames:
        raise ValueError("Workbook has no 'Schema File' sheet")

    data_sheets = [s for s in wb.sheetnames if s != "Schema File"]
    sheet_keys = {_norm_key(s) for s in data_sheets}

    schema = wb["Schema File"]
    delete_rows: list[int] = []
    removed_names: list[str] = []

    for row_idx in range(2, schema.max_row + 1):
        raw = schema.cell(row=row_idx, column=1).value
        if raw is None or str(raw).strip() == "":
            continue
        table_norm = _norm(raw)
        table_key = _norm_key(raw)

        if table_norm in REMOVED_SCHEMA_TABLES:
            delete_rows.append(row_idx)
            removed_names.append(str(raw).strip())
            continue

        if not _schema_has_sheet(table_norm, table_key, sheet_keys):
            delete_rows.append(row_idx)
            removed_names.append(str(raw).strip())

    for row_idx in sorted(delete_rows, reverse=True):
        schema.delete_rows(row_idx, 1)

    wb.save(path)
    return removed_names, data_sheets


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--xlsx", type=Path, default=DEFAULT_XLSX)
    parser.add_argument("--no-backup", action="store_true")
    args = parser.parse_args()

    try:
        removed, sheets = sync_schema(args.xlsx, backup=not args.no_backup)
    except (FileNotFoundError, ValueError) as exc:
        print(exc, file=sys.stderr)
        return 1

    print(f"Workbook: {args.xlsx}")
    print(f"Data sheets: {len(sheets)}")
    if removed:
        print(f"Removed {len(removed)} Schema File row(s):")
        for name in removed:
            print(f"  - {name!r}")
    else:
        print("Schema File already matched workbook (no rows removed).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())