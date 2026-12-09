"""Map Excel / Schema File headers to stable SQL column names."""

from __future__ import annotations

import re
from typing import Any


_INT_HEADERS: dict[int, str] = {
    100: "hundreds",
    50: "fifties",
    0: "ducks",
    4: "four_wkts",
    5: "five_wkts",
    10: "ten_wkts",
}

_EXACT: dict[str, str] = {
    "%w": "pct_w",
    "%l": "pct_l",
    "% tied": "pct_tied",
    "% draw": "pct_draw",
    "%nr": "pct_nr",
    "%": "pct_overall",
    "w/l": "w_l",
    "ct/inn": "ct_inn",
    "no": "no",
    "bf": "bf",
    "hs": "hs",
    "ave": "ave",
    "sr": "sr",
    "rr": "rr",
    "wkts": "wkts",
    "ct": "ct",
    "mdns": "mdns",
    "econ": "econ",
    "bbi": "bbi",
    "4s": "fours",
    "6s": "sixes",
    "series/tournament": "series_tournament",
    "tie+w": "tie_w",
    "tie+l": "tie_l",
    "balls rem": "balls_remaining",
    "record type": "record_type",
    "source list": "source_list",
    "match date": "match_date",
    "scorecard": "scorecard",
    "runs scored in an inns": "runs",
    "max dis inns": "max_dis_inns",
    "dis/inn": "dis_inn",
    "ct wk": "ct_wk",
    "ct fi": "ct_fi",
    "dismissed": "dismissed",
}


def excel_header_to_sql(column: Any) -> str:
    if isinstance(column, bool):
        return str(column).lower()
    if isinstance(column, (int, float)):
        try:
            as_int = int(column)
            if float(column) == as_int and as_int in _INT_HEADERS:
                return _INT_HEADERS[as_int]
        except (TypeError, ValueError):
            pass
    name = str(column).strip()
    key = name.lower()
    if key in _EXACT:
        return _EXACT[key]
    slug = re.sub(r"[^a-z0-9]+", "_", key).strip("_")
    if not slug:
        return "col"
    if slug[0].isdigit():
        return f"col_{slug}"
    return slug