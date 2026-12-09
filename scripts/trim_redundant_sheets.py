"""Remove redundant IPL workbook tabs superseded by Most runs / Best Averages."""

from __future__ import annotations

import argparse
import re
import shutil
import sys
from pathlib import Path

import openpyxl

ROOT = Path(__file__).resolve().parents[1]
_DEFAULT = ROOT / "IPL Updated Dataset.xlsx"
DEFAULT_XLSX = _DEFAULT if _DEFAULT.exists() else ROOT / "IPL Dataset.xlsx"

SHEETS_TO_DROP: tuple[str, ...] = (
    "Most 50s",
    "Highest Strike Rates",
    "Most 6s",
    "Most Wickets",
    "Best Bowling Strike Rates",
    "Most 4 wickets in an Inning",
    "Best 5 wickets in an Inning",
)

# Schema File col A values to remove (exact after normalization).
SCHEMA_TABLE_NAMES_TO_DROP: frozenset[str] = frozenset(
    {
        "most 50s",
        "highest strike rates",
        "most 6s",
        "most wickets",
        "best bowling strike rate",
        "most four-wickets-in-an-innings",
        "most five-wickets-in-an-innings",
    }
)


def _norm_table(value: object) -> str:
    if value is None:
        return ""
    return re.sub(r"\s+", " ", str(value).strip()).lower()


def trim_workbook(path: Path, *, backup: bool = True) -> list[str]:
    if not path.exists():
        raise FileNotFoundError(path)

    if backup:
        shutil.copy2(path, path.with_suffix(path.suffix + ".bak"))

    wb = openpyxl.load_workbook(path)
    removed: list[str] = []
    for name in SHEETS_TO_DROP:
        if name in wb.sheetnames:
            del wb[name]
            removed.append(name)

    schema = wb["Schema File"]
    rows_to_delete: list[int] = []
    for row_idx in range(2, schema.max_row + 1):
        table = _norm_table(schema.cell(row=row_idx, column=1).value)
        if table in SCHEMA_TABLE_NAMES_TO_DROP:
            rows_to_delete.append(row_idx)

    for row_idx in sorted(rows_to_delete, reverse=True):
        schema.delete_rows(row_idx, 1)

    wb.save(path)
    return removed


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--xlsx", type=Path, default=DEFAULT_XLSX)
    parser.add_argument("--no-backup", action="store_true")
    args = parser.parse_args()

    try:
        removed = trim_workbook(args.xlsx, backup=not args.no_backup)
    except FileNotFoundError as exc:
        print(exc, file=sys.stderr)
        return 1

    print(f"Workbook: {args.xlsx}")
    print(f"Removed {len(removed)} sheet(s):")
    for name in removed:
        print(f"  - {name!r}")
    missing = [s for s in SHEETS_TO_DROP if s not in removed]
    if missing:
        print("Already absent:")
        for name in missing:
            print(f"  - {name!r}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())