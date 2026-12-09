"""Union partnership Excel tabs into one row-per-partnership frame for MySQL `partnerships`.

Reads:
  - List of Hundred Partnerships  -> source_list=hundred_partnerships
  - Highest Partnerships by Runs  -> source_list=highest_by_runs

Optional:
  - Highest partnership by Wicket   -> same table after column reorder (source_list=highest_by_wicket)

Does not import only one of the two main tabs (that drops ~28 rows).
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

# Logical fields aligned to Schema File row "List of hundred partnerships".
CANONICAL_COLUMNS: tuple[str, ...] = (
    "partners",
    "runs",
    "wickets",
    "team",
    "opposition",
    "ground",
    "match_date",
    "scorecard",
)

DEDUP_KEY_COLUMNS: tuple[str, ...] = (
    "partners",
    "runs",
    "wickets",
    "team",
    "match_date",
    "ground",
)

SHEET_RUNS = "Highest Partnerships by Runs"
SHEET_HUNDRED = "List of Hundred Partnerships"
SHEET_BY_WICKET = "Highest partnership by Wicket"
SHEET_UNIFIED = "Partnerships"

EXCEL_COLUMNS: tuple[str, ...] = (
    "Partners",
    "Runs",
    "Wickets",
    "Team",
    "Opposition",
    "Ground",
    "Match Date",
    "Scorecard",
    "Source List",
)

SHEETS_TO_REMOVE = (SHEET_RUNS, SHEET_HUNDRED)


def _norm_header(name: object) -> str:
    if name is None or (isinstance(name, float) and pd.isna(name)):
        return ""
    return re.sub(r"\s+", " ", str(name).strip()).lower()


def _to_snake(header: str) -> str:
    return header.replace(" ", "_")


def _cell_str(value: object) -> str:
    if value is None or (isinstance(value, float) and pd.isna(value)):
        return ""
    if isinstance(value, pd.Timestamp):
        return value.strftime("%Y-%m-%d")
    return str(value).strip()


def read_partnership_sheet(path: Path, sheet_name: str, source_list: str) -> pd.DataFrame:
    """Load one tab; normalize headers to canonical snake_case names."""
    raw = pd.read_excel(path, sheet_name=sheet_name, header=0, engine="openpyxl")
    raw = raw.dropna(how="all").dropna(axis=1, how="all")

    rename: dict[str, str] = {}
    for col in raw.columns:
        key = _to_snake(_norm_header(col))
        if key in CANONICAL_COLUMNS:
            rename[col] = key
    df = raw.rename(columns=rename)

    # "Highest partnership by Wicket" lists wickets before partners — same names after rename.
    missing = [c for c in CANONICAL_COLUMNS if c not in df.columns]
    if missing:
        msg = f"{sheet_name!r} missing columns {missing}; got {list(df.columns)}"
        raise ValueError(msg)

    df = df.loc[:, list(CANONICAL_COLUMNS)].copy()
    df["source_list"] = source_list
    return df


def _dedup_key(df: pd.DataFrame) -> pd.Series:
    block = df.loc[:, list(DEDUP_KEY_COLUMNS)].copy()
    for col in DEDUP_KEY_COLUMNS:
        block[col] = block[col].map(lambda x: _cell_str(x).lower())
    return block.agg("|".join, axis=1)


def read_unified_sheet(path: Path) -> pd.DataFrame:
    """Load canonical Partnerships tab (already merged)."""
    raw = pd.read_excel(path, sheet_name=SHEET_UNIFIED, header=0, engine="openpyxl")
    raw = raw.dropna(how="all")
    rename = {
        "Partners": "partners",
        "Runs": "runs",
        "Wickets": "wickets",
        "Team": "team",
        "Opposition": "opposition",
        "Ground": "ground",
        "Match Date": "match_date",
        "Scorecard": "scorecard",
        "Source List": "source_list",
    }
    out = raw.rename(columns=rename)
    return out.loc[:, list(CANONICAL_COLUMNS) + ["source_list"]].copy()


def build_partnerships_dataframe(
    path: Path = DEFAULT_XLSX,
    *,
    include_by_wicket: bool = False,
) -> pd.DataFrame:
    """Stack both main tabs, dedupe on natural key, keep first occurrence (hundred list first)."""
    if not path.exists():
        raise FileNotFoundError(path)

    import openpyxl

    wb = openpyxl.load_workbook(path, read_only=True)
    names = set(wb.sheetnames)
    wb.close()
    if SHEET_UNIFIED in names and SHEET_HUNDRED not in names and SHEET_RUNS not in names:
        return read_unified_sheet(path)

    hundred = read_partnership_sheet(path, SHEET_HUNDRED, "hundred_partnerships")
    by_runs = read_partnership_sheet(path, SHEET_RUNS, "highest_by_runs")
    frames = [hundred, by_runs]

    if include_by_wicket:
        by_wicket = read_partnership_sheet(path, SHEET_BY_WICKET, "highest_by_wicket")
        frames.append(by_wicket)

    stacked = pd.concat(frames, ignore_index=True)
    stacked["_dedup_key"] = _dedup_key(stacked)

    # Prefer row from hundred_partnerships when keys collide (load big list first).
    stacked = stacked.sort_values(
        by="source_list",
        key=lambda s: s.map(
            {
                "hundred_partnerships": 0,
                "highest_by_runs": 1,
                "highest_by_wicket": 2,
            }.get
        ),
    )
    deduped = stacked.drop_duplicates(subset="_dedup_key", keep="first").drop(
        columns="_dedup_key"
    )
    deduped = deduped.reset_index(drop=True)
    return deduped


def to_excel_frame(df: pd.DataFrame) -> pd.DataFrame:
    """Map canonical columns to IPL workbook Title Case headers."""
    out = df.rename(
        columns={
            "partners": "Partners",
            "runs": "Runs",
            "wickets": "Wickets",
            "team": "Team",
            "opposition": "Opposition",
            "ground": "Ground",
            "match_date": "Match Date",
            "scorecard": "Scorecard",
            "source_list": "Source List",
        }
    )
    return out.loc[:, list(EXCEL_COLUMNS)].copy()


def write_unified_workbook(
    path: Path = DEFAULT_XLSX,
    *,
    include_by_wicket: bool = False,
    backup: bool = True,
) -> pd.DataFrame:
    """Add canonical Partnerships sheet, update Schema File, drop merged source tabs."""
    df = build_partnerships_dataframe(path, include_by_wicket=include_by_wicket)
    excel_df = to_excel_frame(df)

    if backup:
        backup_path = path.with_suffix(path.suffix + ".bak")
        shutil.copy2(path, backup_path)

    wb = openpyxl.load_workbook(path)
    for name in (*SHEETS_TO_REMOVE, SHEET_UNIFIED):
        if name in wb.sheetnames:
            del wb[name]

    ws = wb.create_sheet(SHEET_UNIFIED)
    for row in dataframe_to_rows(excel_df, index=False, header=True):
        ws.append(row)

    schema = wb["Schema File"]
    # Excel rows 39–41 (1-based): runs / by-wicket / hundred-list schema lines.
    schema.cell(row=39, column=1, value="Partnerships")
    for col_idx, header in enumerate(EXCEL_COLUMNS, start=2):
        schema.cell(row=39, column=col_idx, value=header)
    for col_idx in range(len(EXCEL_COLUMNS) + 2, 19):
        schema.cell(row=39, column=col_idx, value=None)
    schema.delete_rows(41, 1)  # remove "List of hundred partnerships" schema row

    wb.save(path)
    return df


def print_summary(path: Path, df: pd.DataFrame) -> None:
    print(f"Workbook: {path}")
    print(f"  unified {SHEET_UNIFIED} table: {len(df)} rows")
    print(f"  by source_list:\n{df['source_list'].value_counts().to_string()}")
    import openpyxl

    wb = openpyxl.load_workbook(path, read_only=True)
    sheets = set(wb.sheetnames)
    wb.close()
    if SHEET_UNIFIED in sheets:
        removed = [s for s in SHEETS_TO_REMOVE if s not in sheets]
        if removed:
            print(f"  removed source tabs: {', '.join(removed)}")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--xlsx", type=Path, default=DEFAULT_XLSX)
    parser.add_argument(
        "--include-by-wicket",
        action="store_true",
        help="Also merge 'Highest partnership by Wicket' (11 summary rows, wicket-centric list).",
    )
    parser.add_argument(
        "--csv",
        type=Path,
        default=None,
        help="Write unified data to CSV (e.g. for manual MySQL LOAD).",
    )
    parser.add_argument(
        "--write-xlsx",
        action="store_true",
        help="Write unified Partnerships sheet to IPL Dataset.xlsx (backs up .xlsx.bak).",
    )
    parser.add_argument(
        "--no-backup",
        action="store_true",
        help="Skip .xlsx.bak when using --write-xlsx.",
    )
    args = parser.parse_args()

    try:
        if args.write_xlsx:
            df = write_unified_workbook(
                args.xlsx,
                include_by_wicket=args.include_by_wicket,
                backup=not args.no_backup,
            )
        else:
            df = build_partnerships_dataframe(args.xlsx, include_by_wicket=args.include_by_wicket)
    except (FileNotFoundError, ValueError) as exc:
        print(exc, file=sys.stderr)
        return 1

    print_summary(args.xlsx, df)
    if args.csv:
        args.csv.parent.mkdir(parents=True, exist_ok=True)
        df.to_csv(args.csv, index=False)
        print(f"Wrote {args.csv}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())