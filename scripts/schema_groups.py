"""Group IPL workbook sheets by Schema File column definitions."""

from __future__ import annotations

import re
from difflib import get_close_matches
from pathlib import Path

import openpyxl
import pandas as pd

P = Path(__file__).resolve().parents[1] / "IPL Dataset.xlsx"


def norm(s: str) -> str:
    return re.sub(r"[^a-z0-9]+", "", s.lower())


wb = openpyxl.load_workbook(P, read_only=True, data_only=True)
actual = [s for s in wb.sheetnames if s != "Schema File"]
wb.close()

schema = pd.read_excel(P, sheet_name="Schema File", engine="openpyxl")
groups: dict[tuple[str, ...], dict] = {}

for _, row in schema.iterrows():
    name = row.iloc[0]
    if pd.isna(name):
        continue
    cols = [c for c in row.iloc[1:].tolist() if not (pd.isna(c) or str(c).strip() == "")]
    if not cols:
        continue
    key = tuple(str(c).strip().lower() for c in cols)
    groups.setdefault(key, {"schema_names": [], "cols": cols})
    groups[key]["schema_names"].append(str(name).strip())

actual_map = {norm(s): s for s in actual}
for g in groups.values():
    matched = []
    for sn in g["schema_names"]:
        m = get_close_matches(norm(sn), list(actual_map.keys()), n=1, cutoff=0.55)
        matched.append(actual_map[m[0]] if m else f"UNMAPPED:{sn}")
    g["sheets"] = matched

print(f"Unique schemas in Schema File: {len(groups)}")
print(f"Data sheets in workbook: {len(actual)}\n")

multi = [(k, g) for k, g in groups.items() if len(g["schema_names"]) > 1]
# same column fingerprint used by multiple named tables in schema
same_fp = sorted(multi, key=lambda x: -len(x[1]["schema_names"]))

print("=== Same column layout (Schema File has multiple table names) ===\n")
for key, g in same_fp:
    print(f"{len(g['schema_names'])}x {len(key)} columns:")
    for sn, sh in zip(g["schema_names"], g["sheets"], strict=True):
        print(f"  schema={sn!r} -> sheet={sh!r}")
    print()

# fingerprint collision: different schema names that accidentally share columns
from collections import defaultdict

fp_to_names: defaultdict[tuple[str, ...], list[str]] = defaultdict(list)
for key, g in groups.items():
    for sn in g["schema_names"]:
        fp_to_names[key].append(sn)

print("=== Column fingerprints shared across schema definitions ===\n")
for key, names in sorted(fp_to_names.items(), key=lambda x: -len(x[1])):
    if len(names) > 1:
        print(f"{len(names)} tables, {len(key)} cols: {names}")