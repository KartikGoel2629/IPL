"""Compare IPL Dataset.xlsx sheets by schema and data overlap."""

from __future__ import annotations

import hashlib
import json
import re
import sys
from collections import defaultdict
from pathlib import Path

import openpyxl
import pandas as pd

XLSX = Path(__file__).resolve().parents[1] / "IPL Dataset.xlsx"


def _norm_header(name: object) -> str:
    if name is None:
        return ""
    return re.sub(r"\s+", " ", str(name).strip()).lower()


def schema_fingerprint(columns: list[object]) -> tuple[str, ...]:
    return tuple(_norm_header(c) for c in columns if _norm_header(c))


def dataframe_fingerprint(df: pd.DataFrame) -> str:
    """Stable hash of sorted stringified cell values (ignores row order)."""
    if df.empty:
        return "empty"
    norm = df.copy()
    for col in norm.columns:
        norm[col] = norm[col].map(lambda x: "" if pd.isna(x) else str(x).strip())
    rows = sorted(norm.astype(str).apply(lambda r: "|".join(r.values), axis=1).tolist())
    payload = "\n".join(rows).encode("utf-8")
    return hashlib.sha256(payload).hexdigest()[:16]


def row_set_signature(df: pd.DataFrame) -> frozenset[str]:
    if df.empty:
        return frozenset()
    norm = df.copy()
    for col in norm.columns:
        norm[col] = norm[col].map(lambda x: "" if pd.isna(x) else str(x).strip())
    return frozenset(norm.astype(str).apply(lambda r: "|".join(r.values), axis=1).tolist())


def jaccard(a: frozenset[str], b: frozenset[str]) -> float:
    if not a and not b:
        return 1.0
    if not a or not b:
        return 0.0
    return len(a & b) / len(a | b)


def read_sheet_to_df(path: Path, sheet: str) -> pd.DataFrame:
    df = pd.read_excel(path, sheet_name=sheet, header=0, engine="openpyxl")
    df = df.dropna(how="all").dropna(axis=1, how="all")
    # normalize column names for comparison
    df.columns = [_norm_header(c) if _norm_header(c) else f"col_{i}" for i, c in enumerate(df.columns)]
    return df


def inspect_schema_file(path: Path) -> None:
    wb = openpyxl.load_workbook(path, read_only=True, data_only=True)
    if "Schema File" not in wb.sheetnames:
        print("No 'Schema File' sheet found", file=sys.stderr)
        return
    ws = wb["Schema File"]
    rows = list(ws.iter_rows(values_only=True))
    wb.close()
    print("=== Schema File (raw preview, first 40 rows) ===")
    for i, row in enumerate(rows[:40], 1):
        print(f"{i:3}", row)
    print(f"... total rows in schema sheet: {len(rows)}")


def parse_schema_file_mapping(path: Path) -> dict[str, list[str]]:
    """Try to map sheet name -> column list from Schema File."""
    df = pd.read_excel(path, sheet_name="Schema File", header=None, engine="openpyxl")
    mapping: dict[str, list[str]] = {}
    # Heuristics: find columns that look like sheet names and field lists
    # User schema layout unknown — dump structure for manual + auto detect
    current_sheet: str | None = None
    for _, row in df.iterrows():
        cells = [c for c in row.tolist() if c is not None and str(c).strip()]
        if not cells:
            continue
        first = str(cells[0]).strip()
        # if first cell matches a known pattern (sheet name line)
        if len(cells) == 1 and len(first) < 80:
            current_sheet = first
            mapping.setdefault(current_sheet, [])
        elif current_sheet and len(cells) >= 2:
            # often: field name in col0
            mapping[current_sheet].append(str(cells[0]).strip())
    return mapping


def main() -> None:
    path = XLSX
    if not path.exists():
        print(f"Missing {path}", file=sys.stderr)
        sys.exit(1)

    inspect_schema_file(path)

    wb = openpyxl.load_workbook(path, read_only=True, data_only=True)
    sheets = [s for s in wb.sheetnames if s != "Schema File"]
    wb.close()

    sheet_meta: dict[str, dict] = {}
    by_schema: defaultdict[tuple[str, ...], list[str]] = defaultdict(list)

    for sheet in sheets:
        try:
            df = read_sheet_to_df(path, sheet)
        except Exception as exc:  # noqa: BLE001
            sheet_meta[sheet] = {"error": str(exc)}
            continue
        cols = tuple(df.columns)
        by_schema[cols].append(sheet)
        sheet_meta[sheet] = {
            "columns": list(cols),
            "n_rows": len(df),
            "n_cols": len(cols),
            "data_hash": dataframe_fingerprint(df),
            "row_set_size": len(row_set_signature(df)),
        }
        sheet_meta[sheet]["_df"] = df  # keep for pairwise compare

    print("\n=== Schema groups (identical column headers) ===")
    for cols, names in sorted(by_schema.items(), key=lambda x: (-len(x[1]), x[0])):
        print(f"\n[{len(names)} sheets] columns ({len(cols)}): {list(cols)[:8]}{'...' if len(cols) > 8 else ''}")
        for n in sorted(names):
            m = sheet_meta[n]
            print(f"  - {n!r}: rows={m.get('n_rows')}, hash={m.get('data_hash')}")

    print("\n=== Within-group data comparison ===")
    groups_report = []
    for cols, names in by_schema.items():
        if len(names) < 2:
            continue
        pairs = []
        for i, a in enumerate(names):
            for b in names[i + 1 :]:
                df_a = sheet_meta[a]["_df"]
                df_b = sheet_meta[b]["_df"]
                ha = sheet_meta[a]["data_hash"]
                hb = sheet_meta[b]["data_hash"]
                identical = ha == hb
                sa = row_set_signature(df_a)
                sb = row_set_signature(df_b)
                jac = jaccard(sa, sb)
                a_sub_b = len(sa - sb) / len(sa) if sa else 0.0
                b_sub_a = len(sb - sa) / len(sb) if sb else 0.0
                pairs.append(
                    {
                        "a": a,
                        "b": b,
                        "identical": identical,
                        "jaccard": round(jac, 4),
                        "a_rows_only_pct": round(100 * (1 - b_sub_a if sb else 0), 2),
                        "b_rows_only_pct": round(100 * (1 - a_sub_b if sa else 0), 2),
                        "rows_a": len(df_a),
                        "rows_b": len(df_b),
                    }
                )
        groups_report.append({"columns": list(cols), "sheets": names, "pairs": pairs})

    # print high-signal pairs
    for g in sorted(groups_report, key=lambda x: -len(x["sheets"])):
        print(f"\nGroup ({len(g['sheets'])} sheets): {g['sheets']}")
        for p in sorted(g["pairs"], key=lambda x: (-x["jaccard"], x["a"])):
            flag = "IDENTICAL" if p["identical"] else f"jaccard={p['jaccard']}"
            print(
                f"  {p['a']!r} vs {p['b']!r}: {flag}, "
                f"rows {p['rows_a']}/{p['rows_b']}"
            )

    # dedup recommendations
    print("\n=== Dedup recommendations ===")
    keep: set[str] = set(sheets)
    remove: list[tuple[str, str, str]] = []  # remove, keep, reason

    for cols, names in by_schema.items():
        if len(names) < 2:
            continue
        # cluster by hash
        by_hash: defaultdict[str, list[str]] = defaultdict(list)
        for n in names:
            by_hash[sheet_meta[n]["data_hash"]].append(n)
        for h, cluster in by_hash.items():
            if len(cluster) > 1:
                cluster_sorted = sorted(cluster, key=lambda x: (-sheet_meta[x]["n_rows"], x))
                keeper = cluster_sorted[0]
                for dup in cluster_sorted[1:]:
                    remove.append((dup, keeper, "identical data (same hash)"))

        # near-duplicates: one sheet's rows mostly subset of another with higher jaccard
        for i, a in enumerate(names):
            for b in names[i + 1 :]:
                sa = row_set_signature(sheet_meta[a]["_df"])
                sb = row_set_signature(sheet_meta[b]["_df"])
                if not sa or not sb:
                    continue
                jac = jaccard(sa, sb)
                if jac >= 0.95 and sheet_meta[a]["data_hash"] != sheet_meta[b]["data_hash"]:
                    big, small = (a, b) if len(sa) >= len(sb) else (b, a)
                    ss = row_set_signature(sheet_meta[small]["_df"])
                    bs = row_set_signature(sheet_meta[big]["_df"])
                    if ss <= bs:
                        remove.append((small, big, f"near-duplicate (jaccard={jac:.3f}, subset)"))

    # dedupe remove list
    seen: set[tuple[str, str]] = set()
    unique_remove = []
    for r, k, reason in remove:
        key = (r, k)
        if key not in seen:
            seen.add(key)
            unique_remove.append((r, k, reason))

    for r, k, reason in sorted(unique_remove):
        print(f"  DROP {r!r} -> keep {k!r} ({reason})")

    out = path.parent / "scripts" / "ipl_sheet_analysis.json"
    serializable = {
        "sheet_count_data": len(sheets),
        "schema_groups": [
            {"n_sheets": len(names), "columns": list(cols), "sheets": names} for cols, names in by_schema.items()
        ],
        "sheet_meta": {k: {kk: vv for kk, vv in v.items() if kk != "_df"} for k, v in sheet_meta.items()},
        "dedup_suggestions": [{"drop": r, "keep": k, "reason": reason} for r, k, reason in unique_remove],
    }
    out.write_text(json.dumps(serializable, indent=2), encoding="utf-8")
    print(f"\nWrote {out}")


if __name__ == "__main__":
    main()