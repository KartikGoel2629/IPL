"""Metric definitions (prompt) and user-language synonyms (router)."""

from __future__ import annotations

import re

# Canonical token -> meaning. Injected into the SQL prompt for the chosen L2 only.
GLOSSARY: dict[str, str] = {
    "runs": "Total runs scored in the row's scope (career unless the table is innings/series).",
    "strike_rate": "Runs per 100 balls faced (SR).",
    "average": "Batting average = runs / (innings - not_outs).",
    "economy": "Bowling economy = runs conceded per over.",
    "wickets": "Wickets taken (bowling), not partnership wicket number.",
    "titles": "IPL championships: count winner on series_results, not matches won.",
    "matches_won": "Franchise match wins on team_result_summary.won, not trophies.",
    "catches": "Outfield / general catches on fielding tables. Not wicketkeeper dismissals.",
    "dismissals": "Wicketkeeper dismissals (catches + stumpings) on keeping tables.",
    "stumpings": "Wicketkeeper stumpings (column st), not bowler wickets.",
    "orange_cap": "Most runs in a series extract; season year is often unlabelled.",
    "purple_cap": "Most wickets in a series extract; season year is often unlabelled.",
    "innings": "One knock or one spell, not career totals.",
    "career_hs": "Career high score column hs on batting_career, not batting_innings_high.",
}


# alias (how a user may type) -> canonical token used in L2 phrase matching.
# Longer aliases must be listed first so "wicket keeper" wins over "keeper".
_SYNONYM_PAIRS: tuple[tuple[str, str], ...] = (
    ("wicet keeper", "wicketkeeper"),
    ("wiket keeper", "wicketkeeper"),
    ("wicket-keeper", "wicketkeeper"),
    ("wicket keeper", "wicketkeeper"),
    ("wicket keep", "wicketkeeper"),
    ("wicketkeeping", "wicketkeeper"),
    ("wk keeper", "wicketkeeper"),
    ("wk", "wicketkeeper"),
    ("behind the stumps", "wicketkeeper"),
    ("gloveman", "wicketkeeper"),
    ("glovesman", "wicketkeeper"),
    ("stumped", "stumpings"),
    ("stumping", "stumpings"),
    ("stumpings", "stumpings"),
    ("dismissal", "dismissals"),
    ("dismissals", "dismissals"),
    ("catcher", "catches"),
    ("catchers", "catches"),
    ("catches", "catches"),
    ("catch", "catches"),
    ("fielder", "catches"),
    ("fielding", "catches"),
    ("championships", "titles"),
    ("championship", "titles"),
    ("trophies", "titles"),
    ("trophy", "titles"),
    ("ipl winners", "winning teams"),
    ("season champions", "winning teams"),
    ("season champion", "winning teams"),
    ("ipl winning", "winning teams"),
    ("batsmen", "batter"),
    ("batsman", "batter"),
    ("batters", "batter"),
    ("run scorer", "runs"),
    ("run-scorer", "runs"),
    ("run getter", "runs"),
    ("scorer", "runs"),
    ("strike rate", "strike_rate"),
    ("strikerate", "strike_rate"),
    ("bowling figures", "figures"),
    ("five-wicket haul", "five_wickets"),
    ("five wicket haul", "five_wickets"),
    ("5-wicket haul", "five_wickets"),
    ("5 wicket haul", "five_wickets"),
    ("five-wicket", "five_wickets"),
    ("five wicket", "five_wickets"),
    ("5-wicket", "five_wickets"),
    ("5 wicket", "five_wickets"),
    ("five-for", "five_wickets"),
    ("five for", "five_wickets"),
    ("5-for", "five_wickets"),
    ("fifers", "five_wickets"),
    ("fifer", "five_wickets"),
    ("four-wicket haul", "four_wickets"),
    ("four wicket haul", "four_wickets"),
    ("4-wicket haul", "four_wickets"),
    ("four-wicket", "four_wickets"),
    ("four wicket", "four_wickets"),
    ("4-wicket", "four_wickets"),
    ("4 wicket", "four_wickets"),
    ("four-for", "four_wickets"),
    ("4-for", "four_wickets"),
    ("half centuries", "fifties"),
    ("half-centuries", "fifties"),
    ("half century", "fifties"),
    ("centuries", "hundreds"),
    ("century", "hundreds"),
    ("hundreds", "hundreds"),
    ("hundred", "hundreds"),
    ("maximums", "sixes"),
    ("sixes", "sixes"),
    ("skipper", "captain"),
    ("captained", "captain"),
    ("captaincy", "captain"),
    ("umpired", "umpire"),
    ("umpiring", "umpire"),
    ("opening stand", "opening partnership"),
    ("opening pair", "opening partnership"),
    ("orange-cap", "orange cap"),
    ("purple-cap", "purple cap"),
    ("cheapest spell", "economy innings"),
    ("most expensive spell", "runs conceded"),
    ("win percentage", "win_pct"),
    ("win %", "win_pct"),
    ("win%", "win_pct"),
    ("individual score", "high score"),
    ("highest score", "high score"),
    ("high scores", "high score"),
    ("keeper", "wicketkeeper"),
)


def _alias_pattern(alias: str) -> re.Pattern[str]:
    escaped = re.escape(alias)
    return re.compile(rf"(?<![a-z0-9]){escaped}(?![a-z0-9])")


_COMPILED_SYNONYMS: tuple[tuple[re.Pattern[str], str], ...] = tuple(
    (_alias_pattern(alias), canonical)
    for alias, canonical in sorted(_SYNONYM_PAIRS, key=lambda pair: len(pair[0]), reverse=True)
)


def normalize_question(text: str) -> str:
    """Lowercase, drop quotes, map user synonyms to canonical tokens."""
    q = text.lower().replace("'", "").replace("’", "")
    q = re.sub(r"\s+", " ", q).strip()
    for pattern, canonical in _COMPILED_SYNONYMS:
        q = pattern.sub(canonical, q)
    return re.sub(r"\s+", " ", q).strip()


def glossary_lines(keys: tuple[str, ...]) -> list[str]:
    return [f"{key}: {GLOSSARY[key]}" for key in keys if key in GLOSSARY]
