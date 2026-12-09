"""Union four 11-column bowling spell sheets into one workbook tab + Schema File row.

Sources (same columns, different record lists):
  - List of 4 wickets in an Inning      -> record_type=four_wickets
  - List of 5 wicets in an Inning        -> record_type=five_wickets
  - Best Econom rate in an Inning       -> record_type=best_economy_innings
  - Most runs conceded in an Inning     -> record_type=most_runs_conceded

Best Bowling Figures in Inning (12 cols) is intentionally excluded.
"""

from __future__ import annotations

import argparse
import re
import shutil
import sys
from pathlib import Path

import openpyxl
import pandas as pd
from openpyxl.utils.dataframe import dataframe_to_rows

ROOT = Path(__file__).resolve().parents[1]
_UPDATED = ROOT / "IPL Updated Dataset.xlsx"
DEFAULT_XLSX = _UPDATED if _UPDATED.exists() else ROOT / "IPL Dataset.xlsx"

CANONICAL_COLUMNS: tuple[str, ...] = (
    "player",
    "overs",
    "mdns",
    "runs",
    "wkts",
    "econ",
    "team",
    "opposition",
    "ground",
    "match_date",
    "scorecard",
)

DEDUP_KEY_COLUMNS: tuple[str, ...] = (
    "player",
    "match_date",
    "opposition",
    "wkts",
    "runs",
    "overs",
)

SHEET_UNIFIED = "Bowling Innings"

EXCEL_COLUMNS: tuple[str, ...] = (
    "Player",
    "Overs",
    "Mdns",
    "Runs",
    "Wkts",
    "Econ",
    "Team",
    "Opposition",
    "Ground",
    "Match Date",
    "Scorecard",
    "Record Type",
)

SOURCE_SHEETS: tuple[tuple[str, str], ...] = (
    ("List of 4 wickets in an Inning", "four_wickets"),
    ("List of 5 wicets in an Inning", "five_wickets"),
    ("Best Econom rate in an Inning", "best_economy_innings"),
    ("Most runs conceded in an Inning", "most_runs_conceded"),
)

# Schema File table names to collapse into one definition.
SCHEMA_NAMES_TO_MERGE: frozenset[str] = frozenset(
    {
        "best economy rates in an innings",
        "most runs conceded in an innings",
        "list of four-wickets-in-an-innings",
        "list of five-wickets-in-an-innings",
    }
)

SCHEMA_UNIFIED_NAME = "Bowling innings records"


def _norm_header(name: object) -> str:
    if name is None or (isinstance(name, float) and pd.isna(name)):
        return ""
    return re.sub(r"\s+", " ", str(name).strip()).lower()


def _to_snake(header: str) -> str:
    mapping = {"wkts": "wkts", "mdns": "mdns", "econ": "econ"}
    key = header.replace(" ", "_")
    return mapping.get(key, key)


def _cell_str(value: object) -> str:
    if value is None or (isinstance(value, float) and pd.isna(value)):
        return ""
    if isinstance(value, pd.Timestamp):
        return value.strftime("%Y-%m-%d")
    return str(value).strip()


def read_spell_sheet(path: Path, sheet_name: str, record_type: str) -> pd.DataFrame:
    raw = pd.read_excel(path, sheet_name=sheet_name, header=0, engine="openpyxl")
    raw = raw.dropna(how="all").dropna(axis=1, how="all")

    rename: dict[str, str] = {}
    for col in raw.columns:
        norm = _norm_header(col)
        snake = _to_snake(norm)
        if snake in CANONICAL_COLUMNS:
            rename[col] = snake
    df = raw.rename(columns=rename)

    missing = [c for c in CANONICAL_COLUMNS if c not in df.columns]
    if missing:
        msg = f"{sheet_name!r} missing columns {missing}; got {list(df.columns)}"
        raise ValueError(msg)

    df = df.loc[:, list(CANONICAL_COLUMNS)].copy()
    df["record_type"] = record_type
    return df


def _dedup_key(df: pd.DataFrame) -> pd.Series:
    block = df.loc[:, list(DEDUP_KEY_COLUMNS)].copy()
    for col in DEDUP_KEY_COLUMNS:
        block[col] = block[col].map(lambda x: _cell_str(x).lower())
    return block.agg("|".join, axis=1)


def read_unified_sheet(path: Path) -> pd.DataFrame:
    raw = pd.read_excel(path, sheet_name=SHEET_UNIFIED, header=0, engine="openpyxl")
    raw = raw.dropna(how="all")
    rename = {
        "Player": "player",
        "Overs": "overs",
        "Mdns": "mdns",
        "Runs": "runs",
        "Wkts": "wkts",
        "Econ": "econ",
        "Team": "team",
        "Opposition": "opposition",
        "Ground": "ground",
        "Match Date": "match_date",
        "Scorecard": "scorecard",
        "Record Type": "record_type",
    }
    out = raw.rename(columns=rename)
    return out.loc[:, list(CANONICAL_COLUMNS) + ["record_type"]].copy()


def build_bowling_innings_dataframe(path: Path = DEFAULT_XLSX) -> pd.DataFrame:
    if not path.exists():
        raise FileNotFoundError(path)

    wb = openpyxl.load_workbook(path, read_only=True)
    names = set(wb.sheetnames)
    wb.close()
    source_names = {s[0] for s in SOURCE_SHEETS}
    if SHEET_UNIFIED in names and not names.intersection(source_names):
        return read_unified_sheet(path)

    frames: list[pd.DataFrame] = []
    for sheet_name, record_type in SOURCE_SHEETS:
        if sheet_name not in names:
            raise ValueError(f"Missing workbook tab {sheet_name!r}")
        frames.append(read_spell_sheet(path, sheet_name, record_type))

    stacked = pd.concat(frames, ignore_index=True)
    stacked["_dedup_key"] = (
        stacked["record_type"].astype(str) + "|" + _dedup_key(stacked).astype(str)
    )
    deduped = stacked.drop_duplicates(subset="_dedup_key", keep="first").drop(
        columns="_dedup_key"
    )
    return deduped.reset_index(drop=True)


def to_excel_frame(df: pd.DataFrame) -> pd.DataFrame:
    out = df.rename(
        columns={
            "player": "Player",
            "overs": "Overs",
            "mdns": "Mdns",
            "runs": "Runs",
            "wkts": "Wkts",
            "econ": "Econ",
            "team": "Team",
            "opposition": "Opposition",
            "ground": "Ground",
            "match_date": "Match Date",
            "scorecard": "Scorecard",
            "record_type": "Record Type",
        }
    )
    return out.loc[:, list(EXCEL_COLUMNS)].copy()


def _norm_schema_table(value: object) -> str:
    if value is None or (isinstance(value, float) and pd.isna(value)):
        return ""
    return re.sub(r"\s+", " ", str(value).strip()).lower()


def _update_schema_file(schema_ws: openpyxl.worksheet.worksheet.Worksheet) -> None:
    rows_to_delete: list[int] = []
    keeper_row: int | None = None
    for row_idx in range(2, schema_ws.max_row + 1):
        name = _norm_schema_table(schema_ws.cell(row=row_idx, column=1).value)
        if name in SCHEMA_NAMES_TO_MERGE:
            if keeper_row is None:
                keeper_row = row_idx
            else:
                rows_to_delete.append(row_idx)

    if keeper_row is None:
        keeper_row = schema_ws.max_row + 1

    schema_ws.cell(row=keeper_row, column=1, value=SCHEMA_UNIFIED_NAME)
    for col_idx, header in enumerate(EXCEL_COLUMNS, start=2):
        schema_ws.cell(row=keeper_row, column=col_idx, value=header)
    for col_idx in range(len(EXCEL_COLUMNS) + 2, 19):
        schema_ws.cell(row=keeper_row, column=col_idx, value=None)

    for row_idx in sorted(rows_to_delete, reverse=True):
        schema_ws.delete_rows(row_idx, 1)


def write_unified_workbook(path: Path = DEFAULT_XLSX, *, backup: bool = True) -> pd.DataFrame:
    df = build_bowling_innings_dataframe(path)
    excel_df = to_excel_frame(df)

    if backup:
        backup_path = path.with_suffix(path.suffix + ".bak")
        shutil.copy2(path, backup_path)

    wb = openpyxl.load_workbook(path)
    source_names = [s[0] for s in SOURCE_SHEETS]
    for name in (*source_names, SHEET_UNIFIED):
        if name in wb.sheetnames:
            del wb[name]

    ws = wb.create_sheet(SHEET_UNIFIED)
    for row in dataframe_to_rows(excel_df, index=False, header=True):
        ws.append(row)

    _update_schema_file(wb["Schema File"])
    wb.save(path)
    return df


def print_summary(path: Path, df: pd.DataFrame) -> None:
    print(f"Workbook: {path}")
    print(f"  unified {SHEET_UNIFIED!r}: {len(df)} rows")
    print(f"  by record_type:\n{df['record_type'].value_counts().to_string()}")
    wb = openpyxl.load_workbook(path, read_only=True)
    names = set(wb.sheetnames)
    wb.close()
    missing = [s for s, _ in SOURCE_SHEETS if s not in names]
    if missing:
        print(f"  removed source tabs: {', '.join(missing)}")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--xlsx", type=Path, default=DEFAULT_XLSX)
    parser.add_argument(
        "--write-xlsx",
        action="store_true",
        help="Write unified Bowling Innings sheet and update Schema File.",
    )
    parser.add_argument("--no-backup", action="store_true")
    args = parser.parse_args()

    try:
        if args.write_xlsx:
            df = write_unified_workbook(args.xlsx, backup=not args.no_backup)
        else:
            df = build_bowling_innings_dataframe(args.xlsx)
    except (FileNotFoundError, ValueError) as exc:
        print(exc, file=sys.stderr)
        return 1

    print_summary(args.xlsx, df)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())