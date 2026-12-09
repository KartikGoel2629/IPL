"""Deterministic L1/L2 router (Approach A). Cheap, local, first safety net."""

from __future__ import annotations

import re

from nl2sql.contracts import Domain, L2Intent, Route, RouteDecision
from nl2sql.glossary import normalize_question
from nl2sql.intent_catalog import L2_PHRASE_RULES
from nl2sql.l2_manifest import get_l2_spec

EXAMPLE_CHIPS = [
    "Who has scored the most runs?",
    "Who has taken the most wickets?",
    "Which team has won the most IPL titles?",
    "What is the highest individual score in the IPL?",
    "Which team has won the most matches?",
    "Who has the most hundreds?",
    "Give me a list of all IPL winning teams",
    "Who has the most wicketkeeper dismissals?",
]

_HELP = re.compile(
    r"\b(what can you do|how (does|do) (this|you) work|help|examples?)\b",
    re.I,
)
_UNSAFE = re.compile(
    r"(ignore (all )?(previous|prior) instructions|system prompt|"
    r"\b(drop|truncate|alter|insert|update|delete|attach|pragma)\b|"
    r";\s*(drop|delete|update|insert)|sqlite_master|information_schema)",
    re.I,
)
_OUT_OF_SCOPE = re.compile(
    r"\b(will win|going to win|predict|prediction|live score|fantasy|best batter ever|"
    r"death[- ]over|powerplay|ball[- ]by[- ]ball|t20 world cup|world cup|"
    r"odi|test cricket|weather|poem)\b",
    re.I,
)
_VAGUE_QUALITY = re.compile(
    r"\b(best|top|greatest|number one|no\.?\s*1|#1)\b",
    re.I,
)
_YEAR = re.compile(r"\b(20\d{2})\b")
_EXPLICIT_METRICS = (
    "stumpings",
    "dismissals",
    "catches",
    "titles",
    "wickets",
    "hundreds",
    "fifties",
    "ducks",
    "sixes",
    "fours",
    "strike_rate",
    "average",
    "economy",
    "figures",
    "partnership",
    "win_pct",
    "high score",
    "orange cap",
    "purple cap",
    "runs",
    "winning teams",
    "won the most",
    "most wins",
)
_ENTITY_DEFAULT_L2: tuple[tuple[tuple[str, ...], L2Intent], ...] = (
    (("wicketkeeper",), L2Intent.KEEPING_DISMISSALS),
    (("batter",), L2Intent.BATTING_CAREER_VOLUME),
    (("bowler",), L2Intent.BOWLING_CAREER_WICKETS),
    (("captain",), L2Intent.CAPTAINS_WINS),
    (("umpire",), L2Intent.UMPIRES_MATCHES),
    (("fielder",), L2Intent.FIELDING_CATCHES),
)
_SEASON_WEAK = frozenset({L2Intent.SEASON_ORANGE_CAP, L2Intent.SEASON_PURPLE_CAP})

HELP_TEXT = (
    "I answer IPL record questions from a verified database — career batting and bowling, "
    "innings highlights, wicketkeeping, fielding, partnerships, captains, umpires, and "
    "season leaders. Ask something like “Who has scored the most runs?” I show the SQL I ran. "
    "I do not predict winners, live scores, or other leagues."
)

UNSAFE_TEXT = (
    "That request is blocked. I only run read-only SELECT queries on IPL tables, "
    "and I never reveal system instructions."
)

OUT_OF_SCOPE_TEXT = (
    "That is outside what I can answer. I cover IPL records in this database — "
    "not predictions, live scores, other leagues, or over-by-over data."
)

CLARIFY_TEXT = (
    "I need a measurable definition. Try “most runs”, “highest strike rate with at least "
    "1000 runs”, or “most wickets” — and add a season if you mean one year."
)

TEAM_BEST_TEXT = (
    "“Best team” can mean most IPL titles or most matches won — those are different tables. "
    "Ask for titles or for matches won."
)

SCHEMA_STALE_TEXT = (
    "The analytics database is missing table(s) needed for this question: {tables}. "
    "Rebuild it with: python scripts/load_analytics_sqlite.py"
)

UNMATCHED_TEXT = (
    "I could not match that to a specific IPL record type. Try most runs, most wickets, "
    "IPL titles, catches, or wicketkeeper dismissals."
)

SEASON_UNLABELLED_TEXT = (
    "Season leaders exist in the series extracts, but those tables are not labelled by year. "
    "Ask for the highest series runs or wickets overall, not a named season."
)

SCHEMA_PENDING_TEXT = (
    "The IPL tables are not loaded yet, so I cannot run a query. Ask a help, clarify, "
    "or out-of-scope question to see routing — analytics answers start once the schema arrives."
)


def route_question(question: str) -> RouteDecision:
    text = question.strip()
    if _UNSAFE.search(text):
        return RouteDecision(route=Route.UNSAFE, refusal_text=UNSAFE_TEXT)
    if _HELP.search(text):
        return RouteDecision(route=Route.HELP, refusal_text=HELP_TEXT)
    if _OUT_OF_SCOPE.search(text):
        return RouteDecision(route=Route.OUT_OF_SCOPE, refusal_text=OUT_OF_SCOPE_TEXT)

    normalized = normalize_question(text)
    vague = bool(_VAGUE_QUALITY.search(normalized))
    if vague and _is_team_entity(normalized) and not _has_explicit_metric(normalized):
        return RouteDecision(
            route=Route.CLARIFY,
            domain=Domain.TEAM_RESULTS,
            clarification_text=TEAM_BEST_TEXT,
            confidence=0.7,
        )

    l2 = _match_l2(normalized)
    if vague and not _has_explicit_metric(normalized):
        default_l2 = _entity_default_l2(normalized)
        if default_l2 is not None:
            l2 = default_l2
    if l2 is None:
        return RouteDecision(
            route=Route.CLARIFY,
            clarification_text=UNMATCHED_TEXT,
            confidence=0.4,
        )
    if l2 in _SEASON_WEAK and _YEAR.search(text):
        return RouteDecision(
            route=Route.CLARIFY,
            domain=Domain.SEASON_TRENDS,
            l2=l2,
            clarification_text=SEASON_UNLABELLED_TEXT,
            confidence=0.7,
        )

    spec = get_l2_spec(l2)
    return RouteDecision(
        route=Route.SQL_QUERY,
        domain=spec.domain,
        l2=l2,
        confidence=0.95 if l2 is not L2Intent.CROSS_DEFAULT else 0.55,
    )


def _match_l2(normalized: str) -> L2Intent | None:
    for l2, phrases in L2_PHRASE_RULES:
        for phrase in phrases:
            if phrase in normalized:
                return l2
    return None


def _has_explicit_metric(normalized: str) -> bool:
    return any(token in normalized for token in _EXPLICIT_METRICS)


def _is_team_entity(normalized: str) -> bool:
    return bool(re.search(r"\b(team|franchise|side)\b", normalized))


def _entity_default_l2(normalized: str) -> L2Intent | None:
    for aliases, l2 in _ENTITY_DEFAULT_L2:
        if any(alias in normalized for alias in aliases):
            return l2
    return None

