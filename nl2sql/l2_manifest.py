"""L2 grain → allowed tables/columns (Approach A schema pruning)."""

from __future__ import annotations

from dataclasses import dataclass

from nl2sql.contracts import Domain, L2Intent

_BATTING_CAREER_COLS = (
    "player",
    "span",
    "mat",
    "inns",
    "no",
    "runs",
    "hs",
    "ave",
    "bf",
    "sr",
    "hundreds",
    "fifties",
    "ducks",
    "fours",
    "sixes",
)
_BOWLING_CAREER_COLS = (
    "player",
    "span",
    "mat",
    "overs",
    "mdns",
    "balls",
    "runs",
    "wkts",
    "bbi",
    "ave",
    "econ",
    "sr",
    "four_wkts",
    "five_wkts",
    "ten_wkts",
)
_BOWLING_INNINGS_COLS = (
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
    "record_type",
)
_INNINGS_BATTING_COLS = (
    "player",
    "runs",
    "balls",
    "fours",
    "sixes",
    "sr",
    "team",
    "opposition",
    "ground",
    "match_date",
)


@dataclass(frozen=True, slots=True)
class GrainMeaning:
    rank_column: str
    rank_descending: bool = True
    forbidden_tables: tuple[str, ...] = ()
    meaning: str = ""


# Default ranking / grain meaning for “best / top / greatest” and the SQL prompt.
GRAIN_SEMANTICS: dict[L2Intent, GrainMeaning] = {
    L2Intent.TEAM_RESULTS_TITLES: GrainMeaning(
        "titles",
        meaning="Most IPL titles = COUNT(winner) on series_results.",
        forbidden_tables=("team_result_summary", "batting_career"),
    ),
    L2Intent.TEAM_RESULTS_CHAMPION_LIST: GrainMeaning(
        "season",
        rank_descending=False,
        meaning="One row per season champion, not a ranking of ‘best team’.",
        forbidden_tables=("batting_career", "team_result_summary"),
    ),
    L2Intent.TEAM_RESULTS_WINS: GrainMeaning(
        "won",
        meaning="Most matches won on team_result_summary, not trophies.",
        forbidden_tables=("series_results",),
    ),
    L2Intent.TEAM_RESULTS_WIN_PCT: GrainMeaning("pct_w"),
    L2Intent.TEAM_RESULTS_HIGH_TOTAL: GrainMeaning("score"),
    L2Intent.TEAM_RESULTS_LOW_TOTAL: GrainMeaning("score", rank_descending=False),
    L2Intent.BATTING_CAREER_VOLUME: GrainMeaning(
        "runs",
        meaning="Best batter with no metric = most career runs.",
        forbidden_tables=("batting_innings_high",),
    ),
    L2Intent.BATTING_CAREER_RATES: GrainMeaning("ave"),
    L2Intent.BATTING_CAREER_HUNDREDS: GrainMeaning("hundreds"),
    L2Intent.BATTING_CAREER_FIFTIES: GrainMeaning("fifties"),
    L2Intent.BATTING_CAREER_DUCKS: GrainMeaning("ducks"),
    L2Intent.BATTING_CAREER_BOUNDARIES: GrainMeaning("sixes"),
    L2Intent.BATTING_CAREER_HIGH_SCORE: GrainMeaning("hs"),
    L2Intent.BATTING_INNINGS_HIGH_SCORE: GrainMeaning("runs"),
    L2Intent.BATTING_INNINGS_SIXES: GrainMeaning("sixes"),
    L2Intent.BATTING_INNINGS_STRIKE_RATE: GrainMeaning("sr"),
    L2Intent.BOWLING_CAREER_WICKETS: GrainMeaning(
        "wkts",
        meaning="Best bowler with no metric = most career wickets.",
    ),
    L2Intent.BOWLING_CAREER_RATES: GrainMeaning("ave", rank_descending=False),
    L2Intent.BOWLING_CAREER_ECONOMY: GrainMeaning("econ", rank_descending=False),
    L2Intent.BOWLING_CAREER_HAULS: GrainMeaning("five_wkts"),
    L2Intent.BOWLING_INNINGS_BEST_FIGURES: GrainMeaning("wkts"),
    L2Intent.FIELDING_CATCHES: GrainMeaning(
        "ct",
        meaning="Best fielder / catcher = most career catches.",
        forbidden_tables=("keeping_career",),
    ),
    L2Intent.KEEPING_DISMISSALS: GrainMeaning(
        "dismissed",
        meaning="Best wicketkeeper with no metric = most dismissals.",
        forbidden_tables=("fielding_career", "batting_career"),
    ),
    L2Intent.KEEPING_STUMPINGS: GrainMeaning(
        "st",
        meaning="Stumpings only (column st), not total dismissals.",
        forbidden_tables=("fielding_career",),
    ),
    L2Intent.PARTNERSHIPS_HIGHEST: GrainMeaning("runs"),
    L2Intent.CAPTAINS_MATCHES: GrainMeaning("mat"),
    L2Intent.CAPTAINS_WINS: GrainMeaning(
        "won",
        meaning="Best captain with no metric = most wins as captain.",
    ),
    L2Intent.CAPTAINS_WIN_PCT: GrainMeaning("pct_w"),
    L2Intent.SEASON_ORANGE_CAP: GrainMeaning("runs"),
    L2Intent.SEASON_PURPLE_CAP: GrainMeaning("wkts"),
    L2Intent.APPEARANCES_MATCHES: GrainMeaning("mat"),
    L2Intent.UMPIRES_MATCHES: GrainMeaning("matches"),
}


@dataclass(frozen=True, slots=True)
class L2Spec:
    l2: L2Intent
    domain: Domain
    primary_table: str
    columns: tuple[str, ...]
    extra_table_columns: tuple[tuple[str, tuple[str, ...]], ...] = ()
    hints: tuple[str, ...] = ()
    glossary_keys: tuple[str, ...] = ()
    user_synonyms: tuple[str, ...] = ()
    template_sql: str | None = None
    rank_column: str | None = None
    rank_descending: bool = True
    forbidden_tables: tuple[str, ...] = ()
    meaning: str = ""


def _spec(
    l2: L2Intent,
    domain: Domain,
    table: str,
    columns: tuple[str, ...],
    *,
    sql: str | None = None,
    hints: tuple[str, ...] = (),
    glossary_keys: tuple[str, ...] = (),
    user_synonyms: tuple[str, ...] = (),
    extra: tuple[tuple[str, tuple[str, ...]], ...] = (),
) -> L2Spec:
    grain = GRAIN_SEMANTICS.get(l2)
    return L2Spec(
        l2=l2,
        domain=domain,
        primary_table=table,
        columns=columns,
        extra_table_columns=extra,
        hints=hints,
        glossary_keys=glossary_keys,
        user_synonyms=user_synonyms,
        template_sql=sql,
        rank_column=grain.rank_column if grain else None,
        rank_descending=grain.rank_descending if grain else True,
        forbidden_tables=grain.forbidden_tables if grain else (),
        meaning=grain.meaning if grain else "",
    )


_SPECS: dict[L2Intent, L2Spec] = {
    L2Intent.TEAM_RESULTS_TITLES: _spec(
        L2Intent.TEAM_RESULTS_TITLES,
        Domain.TEAM_RESULTS,
        "series_results",
        ("series_tournament", "season", "winner"),
        sql=(
            "SELECT winner, COUNT(*) AS titles FROM series_results "
            "GROUP BY winner ORDER BY titles DESC LIMIT 1"
        ),
        hints=("Count IPL championships with COUNT(winner). Not team_result_summary.won.",),
        glossary_keys=("titles",),
        user_synonyms=("titles", "trophy", "championships"),
    ),
    L2Intent.TEAM_RESULTS_CHAMPION_LIST: _spec(
        L2Intent.TEAM_RESULTS_CHAMPION_LIST,
        Domain.TEAM_RESULTS,
        "series_results",
        ("series_tournament", "season", "winner"),
        sql="SELECT season, winner FROM series_results ORDER BY season",
        hints=(
            "One row per IPL season champion. Use only series_results.",
            "Do not use batting_career.",
            "Do not filter series_tournament = 'IPL'.",
        ),
        glossary_keys=("titles",),
        user_synonyms=("winning teams", "ipl winners", "champions"),
    ),
    L2Intent.TEAM_RESULTS_MATCHES: _spec(
        L2Intent.TEAM_RESULTS_MATCHES,
        Domain.TEAM_RESULTS,
        "matches",
        ("team_1", "team_2", "winner", "margin", "ground", "match_date"),
        sql="SELECT team_1, team_2, winner, ground, match_date FROM matches LIMIT 20",
        hints=("Each row is one match. Winner is the team that won that fixture.",),
    ),
    L2Intent.TEAM_RESULTS_WINS: _spec(
        L2Intent.TEAM_RESULTS_WINS,
        Domain.TEAM_RESULTS,
        "team_result_summary",
        ("team", "span", "mat", "won", "lost", "w_l", "pct_w"),
        sql="SELECT team, won FROM team_result_summary ORDER BY won DESC LIMIT 1",
        glossary_keys=("matches_won",),
        user_synonyms=("most wins", "matches won"),
    ),
    L2Intent.TEAM_RESULTS_WIN_PCT: _spec(
        L2Intent.TEAM_RESULTS_WIN_PCT,
        Domain.TEAM_RESULTS,
        "team_result_summary",
        ("team", "span", "mat", "won", "lost", "pct_w"),
        sql="SELECT team, pct_w, mat FROM team_result_summary ORDER BY pct_w DESC LIMIT 1",
        hints=("Use pct_w. Prefer a minimum mat filter if the question mentions one.",),
    ),
    L2Intent.TEAM_RESULTS_HIGH_TOTAL: _spec(
        L2Intent.TEAM_RESULTS_HIGH_TOTAL,
        Domain.TEAM_RESULTS,
        "team_innings_high",
        ("team", "score", "overs", "opposition", "ground", "match_date"),
        sql=(
            "SELECT team, score, opposition, ground FROM team_innings_high "
            "ORDER BY score DESC LIMIT 1"
        ),
        glossary_keys=("innings",),
    ),
    L2Intent.TEAM_RESULTS_LOW_TOTAL: _spec(
        L2Intent.TEAM_RESULTS_LOW_TOTAL,
        Domain.TEAM_RESULTS,
        "team_innings_low",
        ("team", "score", "overs", "opposition", "ground", "match_date"),
        sql=(
            "SELECT team, score, opposition, ground FROM team_innings_low "
            "ORDER BY score ASC LIMIT 1"
        ),
    ),
    L2Intent.TEAM_RESULTS_LARGE_MARGIN: _spec(
        L2Intent.TEAM_RESULTS_LARGE_MARGIN,
        Domain.TEAM_RESULTS,
        "match_margins_large",
        ("winner", "margin", "balls_remaining", "opposition", "ground", "match_date"),
        sql=(
            "SELECT winner, margin, opposition, ground FROM match_margins_large LIMIT 10"
        ),
        hints=("Notable large wins only, not every match.",),
    ),
    L2Intent.TEAM_RESULTS_SMALL_MARGIN: _spec(
        L2Intent.TEAM_RESULTS_SMALL_MARGIN,
        Domain.TEAM_RESULTS,
        "match_margins_small",
        ("winner", "margin", "balls_remaining", "opposition", "ground", "match_date"),
        sql="SELECT winner, margin, opposition, ground FROM match_margins_small LIMIT 10",
    ),
    L2Intent.BATTING_CAREER_VOLUME: _spec(
        L2Intent.BATTING_CAREER_VOLUME,
        Domain.BATTING_CAREER,
        "batting_career",
        _BATTING_CAREER_COLS,
        sql="SELECT player, runs FROM batting_career ORDER BY runs DESC LIMIT 1",
        hints=("Career batting leaderboard (top-N export), not every IPL player.",),
        glossary_keys=("runs",),
        user_synonyms=("scorer", "run getter", "batter"),
    ),
    L2Intent.BATTING_CAREER_RATES: _spec(
        L2Intent.BATTING_CAREER_RATES,
        Domain.BATTING_CAREER,
        "batting_career_avg",
        _BATTING_CAREER_COLS,
        sql=(
            "SELECT player, ave, runs FROM batting_career_avg "
            "WHERE runs >= 500 ORDER BY ave DESC LIMIT 1"
        ),
        hints=("Minimum qualification: runs >= 500 before ranking average or strike rate.",),
        glossary_keys=("average", "strike_rate"),
    ),
    L2Intent.BATTING_CAREER_HUNDREDS: _spec(
        L2Intent.BATTING_CAREER_HUNDREDS,
        Domain.BATTING_CAREER,
        "batting_career",
        ("player", "runs", "hundreds", "fifties", "mat", "inns"),
        sql="SELECT player, hundreds FROM batting_career ORDER BY hundreds DESC LIMIT 10",
        user_synonyms=("hundreds", "centuries", "tons"),
    ),
    L2Intent.BATTING_CAREER_FIFTIES: _spec(
        L2Intent.BATTING_CAREER_FIFTIES,
        Domain.BATTING_CAREER,
        "batting_career",
        ("player", "runs", "fifties", "hundreds"),
        sql="SELECT player, fifties FROM batting_career ORDER BY fifties DESC LIMIT 10",
        user_synonyms=("fifties", "half centuries"),
    ),
    L2Intent.BATTING_CAREER_DUCKS: _spec(
        L2Intent.BATTING_CAREER_DUCKS,
        Domain.BATTING_CAREER,
        "batting_career_ducks",
        _BATTING_CAREER_COLS,
        sql="SELECT player, ducks FROM batting_career_ducks ORDER BY ducks DESC LIMIT 10",
    ),
    L2Intent.BATTING_CAREER_BOUNDARIES: _spec(
        L2Intent.BATTING_CAREER_BOUNDARIES,
        Domain.BATTING_CAREER,
        "batting_career",
        ("player", "runs", "fours", "sixes"),
        sql="SELECT player, sixes, fours FROM batting_career ORDER BY sixes DESC LIMIT 10",
        hints=("Career 4s/6s on batting_career. Innings sixes use batting_innings_sixes.",),
        user_synonyms=("sixes", "maximums", "fours"),
    ),
    L2Intent.BATTING_CAREER_HIGH_SCORE: _spec(
        L2Intent.BATTING_CAREER_HIGH_SCORE,
        Domain.BATTING_CAREER,
        "batting_career",
        ("player", "hs", "runs"),
        sql="SELECT player, hs FROM batting_career ORDER BY hs DESC LIMIT 1",
        glossary_keys=("career_hs",),
    ),
    L2Intent.BATTING_INNINGS_HIGH_SCORE: _spec(
        L2Intent.BATTING_INNINGS_HIGH_SCORE,
        Domain.BATTING_INNINGS,
        "batting_innings_high",
        ("player", "runs", "balls", "fours", "sixes", "sr", "team", "opposition", "ground", "match_date"),
        sql=(
            "SELECT player, runs, opposition, ground FROM batting_innings_high "
            "ORDER BY runs DESC LIMIT 1"
        ),
        glossary_keys=("innings",),
        user_synonyms=("high score", "individual score"),
    ),
    L2Intent.BATTING_INNINGS_HUNDREDS: _spec(
        L2Intent.BATTING_INNINGS_HUNDREDS,
        Domain.BATTING_INNINGS,
        "batting_innings_hundreds",
        ("player", "hs", "runs", "balls", "fours", "sixes", "sr", "team", "opposition", "ground", "match_date"),
        sql="SELECT player, runs, balls, opposition FROM batting_innings_hundreds LIMIT 20",
        hints=("One row per listed hundred. Career hundred counts are on batting_career.",),
    ),
    L2Intent.BATTING_INNINGS_SIXES: _spec(
        L2Intent.BATTING_INNINGS_SIXES,
        Domain.BATTING_INNINGS,
        "batting_innings_sixes",
        _INNINGS_BATTING_COLS,
        sql=(
            "SELECT player, sixes, runs, opposition FROM batting_innings_sixes "
            "ORDER BY sixes DESC LIMIT 1"
        ),
        glossary_keys=("innings",),
    ),
    L2Intent.BATTING_INNINGS_STRIKE_RATE: _spec(
        L2Intent.BATTING_INNINGS_STRIKE_RATE,
        Domain.BATTING_INNINGS,
        "batting_innings_sr",
        _INNINGS_BATTING_COLS,
        sql=(
            "SELECT player, sr, runs, balls FROM batting_innings_sr "
            "WHERE balls >= 10 ORDER BY sr DESC LIMIT 1"
        ),
        hints=("Minimum qualification: balls >= 10 so a one-ball six is not the strike-rate leader.",),
        glossary_keys=("strike_rate", "innings"),
    ),
    L2Intent.BOWLING_CAREER_WICKETS: _spec(
        L2Intent.BOWLING_CAREER_WICKETS,
        Domain.BOWLING_CAREER,
        "bowling_career",
        _BOWLING_CAREER_COLS,
        sql="SELECT player, wkts FROM bowling_career ORDER BY wkts DESC LIMIT 1",
        glossary_keys=("wickets",),
        user_synonyms=("wickets", "bowler", "scalps"),
    ),
    L2Intent.BOWLING_CAREER_RATES: _spec(
        L2Intent.BOWLING_CAREER_RATES,
        Domain.BOWLING_CAREER,
        "bowling_career",
        _BOWLING_CAREER_COLS,
        sql=(
            "SELECT player, ave, wkts FROM bowling_career "
            "WHERE wkts >= 50 ORDER BY ave ASC LIMIT 1"
        ),
        glossary_keys=("average",),
    ),
    L2Intent.BOWLING_CAREER_ECONOMY: _spec(
        L2Intent.BOWLING_CAREER_ECONOMY,
        Domain.BOWLING_CAREER,
        "bowling_career_econ",
        _BOWLING_CAREER_COLS,
        sql=(
            "SELECT player, econ, wkts, overs FROM bowling_career_econ "
            "WHERE overs >= 50 ORDER BY econ ASC LIMIT 1"
        ),
        glossary_keys=("economy",),
    ),
    L2Intent.BOWLING_CAREER_HAULS: _spec(
        L2Intent.BOWLING_CAREER_HAULS,
        Domain.BOWLING_CAREER,
        "bowling_career",
        ("player", "wkts", "four_wkts", "five_wkts", "ten_wkts"),
        sql=(
            "SELECT player, five_wkts, four_wkts FROM bowling_career "
            "ORDER BY five_wkts DESC LIMIT 10"
        ),
        hints=("Career haul counts. Spell lists use bowling_innings.record_type.",),
    ),
    L2Intent.BOWLING_CAREER_BBI: _spec(
        L2Intent.BOWLING_CAREER_BBI,
        Domain.BOWLING_CAREER,
        "bowling_career",
        ("player", "bbi", "wkts"),
        sql="SELECT player, bbi, wkts FROM bowling_career LIMIT 20",
    ),
    L2Intent.BOWLING_INNINGS_BEST_FIGURES: _spec(
        L2Intent.BOWLING_INNINGS_BEST_FIGURES,
        Domain.BOWLING_INNINGS,
        "bowling_figures",
        (
            "player",
            "overs",
            "mdns",
            "runs",
            "wkts",
            "econ",
            "team",
            "inns",
            "opposition",
            "ground",
            "match_date",
        ),
        sql=(
            "SELECT player, wkts, runs, opposition FROM bowling_figures "
            "ORDER BY wkts DESC, runs ASC LIMIT 1"
        ),
        glossary_keys=("innings",),
    ),
    L2Intent.BOWLING_INNINGS_FOUR_WICKETS: _spec(
        L2Intent.BOWLING_INNINGS_FOUR_WICKETS,
        Domain.BOWLING_INNINGS,
        "bowling_innings",
        _BOWLING_INNINGS_COLS,
        sql=(
            "SELECT player, wkts, runs, opposition FROM bowling_innings "
            "WHERE record_type = 'four_wickets' LIMIT 20"
        ),
        hints=("Filter record_type = 'four_wickets'.",),
    ),
    L2Intent.BOWLING_INNINGS_FIVE_WICKETS: _spec(
        L2Intent.BOWLING_INNINGS_FIVE_WICKETS,
        Domain.BOWLING_INNINGS,
        "bowling_innings",
        _BOWLING_INNINGS_COLS,
        sql=(
            "SELECT player, wkts, runs, opposition FROM bowling_innings "
            "WHERE record_type = 'five_wickets' LIMIT 20"
        ),
        hints=("Filter record_type = 'five_wickets'.",),
        user_synonyms=("fifer", "five-for", "5-wicket"),
    ),
    L2Intent.BOWLING_INNINGS_ECONOMY: _spec(
        L2Intent.BOWLING_INNINGS_ECONOMY,
        Domain.BOWLING_INNINGS,
        "bowling_innings",
        _BOWLING_INNINGS_COLS,
        sql=(
            "SELECT player, econ, overs, opposition FROM bowling_innings "
            "WHERE record_type = 'best_economy_innings' ORDER BY econ ASC LIMIT 1"
        ),
        hints=("Filter record_type = 'best_economy_innings'.",),
        glossary_keys=("economy", "innings"),
    ),
    L2Intent.BOWLING_INNINGS_CONCEDED: _spec(
        L2Intent.BOWLING_INNINGS_CONCEDED,
        Domain.BOWLING_INNINGS,
        "bowling_innings",
        _BOWLING_INNINGS_COLS,
        sql=(
            "SELECT player, runs, overs, opposition FROM bowling_innings "
            "WHERE record_type = 'most_runs_conceded' ORDER BY runs DESC LIMIT 1"
        ),
        hints=("Filter record_type = 'most_runs_conceded'.",),
    ),
    L2Intent.BOWLING_INNINGS_STRIKE_RATE: _spec(
        L2Intent.BOWLING_INNINGS_STRIKE_RATE,
        Domain.BOWLING_INNINGS,
        "bowling_innings_sr",
        (
            "player",
            "overs",
            "mdns",
            "runs",
            "wkts",
            "sr",
            "team",
            "opposition",
            "ground",
            "match_date",
        ),
        sql=(
            "SELECT player, sr, wkts, runs FROM bowling_innings_sr "
            "WHERE wkts >= 1 AND overs >= 2 ORDER BY sr ASC LIMIT 1"
        ),
        hints=("Minimum qualification: at least 1 wicket and 2 overs.",),
        glossary_keys=("strike_rate", "innings"),
    ),
    L2Intent.FIELDING_CATCHES: _spec(
        L2Intent.FIELDING_CATCHES,
        Domain.FIELDING,
        "fielding_career",
        ("player", "span", "mat", "inns", "ct", "max", "ct_inn"),
        sql="SELECT player, ct FROM fielding_career ORDER BY ct DESC LIMIT 1",
        hints=("Do not use keeping_career. That is wicketkeeper dismissals.",),
        glossary_keys=("catches",),
        user_synonyms=("catches", "catcher", "fielder"),
    ),
    L2Intent.FIELDING_CATCHES_INNINGS: _spec(
        L2Intent.FIELDING_CATCHES_INNINGS,
        Domain.FIELDING,
        "fielding_innings",
        ("player", "ct_fi", "inns", "team", "opposition", "ground", "match_date"),
        sql=(
            "SELECT player, ct_fi, opposition FROM fielding_innings "
            "ORDER BY ct_fi DESC LIMIT 1"
        ),
        glossary_keys=("innings", "catches"),
    ),
    L2Intent.FIELDING_CATCHES_SERIES: _spec(
        L2Intent.FIELDING_CATCHES_SERIES,
        Domain.FIELDING,
        "fielding_series",
        ("player", "mat", "inns", "ct", "dismissed", "max", "ct_inn"),
        sql="SELECT player, ct FROM fielding_series ORDER BY ct DESC LIMIT 1",
        glossary_keys=("catches",),
    ),
    L2Intent.KEEPING_DISMISSALS: _spec(
        L2Intent.KEEPING_DISMISSALS,
        Domain.KEEPING,
        "keeping_career",
        ("player", "span", "mat", "inns", "dismissed", "ct", "st", "max_dis_inns", "dis_inn"),
        sql="SELECT player, dismissed FROM keeping_career ORDER BY dismissed DESC LIMIT 1",
        hints=("Wicketkeeper career dismissals. Do not use fielding_career.",),
        glossary_keys=("dismissals", "stumpings"),
        user_synonyms=("wicketkeeper", "keeper", "wk", "gloves"),
    ),
    L2Intent.KEEPING_STUMPINGS: _spec(
        L2Intent.KEEPING_STUMPINGS,
        Domain.KEEPING,
        "keeping_career",
        ("player", "st", "dismissed", "ct", "mat"),
        sql="SELECT player, st FROM keeping_career ORDER BY st DESC LIMIT 1",
        glossary_keys=("stumpings",),
        user_synonyms=("stumpings", "stumped"),
    ),
    L2Intent.KEEPING_INNINGS: _spec(
        L2Intent.KEEPING_INNINGS,
        Domain.KEEPING,
        "keeping_innings",
        (
            "player",
            "dismissed",
            "ct_wk",
            "st",
            "inns",
            "team",
            "opposition",
            "ground",
            "match_date",
        ),
        sql=(
            "SELECT player, dismissed, opposition FROM keeping_innings "
            "ORDER BY dismissed DESC LIMIT 1"
        ),
        glossary_keys=("innings", "dismissals"),
    ),
    L2Intent.KEEPING_SERIES: _spec(
        L2Intent.KEEPING_SERIES,
        Domain.KEEPING,
        "keeping_series",
        ("player", "mat", "inns", "dismissed", "ct", "st", "max_dis_inns", "dis_inn"),
        sql="SELECT player, dismissed FROM keeping_series ORDER BY dismissed DESC LIMIT 1",
    ),
    L2Intent.PARTNERSHIPS_HIGHEST: _spec(
        L2Intent.PARTNERSHIPS_HIGHEST,
        Domain.PARTNERSHIPS,
        "partnerships",
        (
            "partners",
            "runs",
            "wickets",
            "team",
            "opposition",
            "ground",
            "match_date",
            "source_list",
        ),
        sql=(
            "SELECT partners, runs, team, opposition FROM partnerships "
            "ORDER BY runs DESC LIMIT 1"
        ),
        user_synonyms=("partnership", "stand"),
    ),
    L2Intent.PARTNERSHIPS_HUNDREDS: _spec(
        L2Intent.PARTNERSHIPS_HUNDREDS,
        Domain.PARTNERSHIPS,
        "partnerships",
        (
            "partners",
            "runs",
            "wickets",
            "team",
            "opposition",
            "ground",
            "source_list",
        ),
        sql=(
            "SELECT partners, runs, team FROM partnerships "
            "WHERE source_list = 'hundred_partnerships' OR runs >= 100 "
            "ORDER BY runs DESC LIMIT 20"
        ),
    ),
    L2Intent.PARTNERSHIPS_BY_WICKET: _spec(
        L2Intent.PARTNERSHIPS_BY_WICKET,
        Domain.PARTNERSHIPS,
        "partnerships_by_wicket",
        ("wickets", "runs", "partners", "team", "opposition", "ground", "match_date"),
        sql=(
            "SELECT wickets, partners, runs, team FROM partnerships_by_wicket "
            "ORDER BY runs DESC LIMIT 10"
        ),
        hints=("Column wickets is the wicket number (1 = opening), not bowling wickets.",),
    ),
    L2Intent.CAPTAINS_MATCHES: _spec(
        L2Intent.CAPTAINS_MATCHES,
        Domain.CAPTAINS,
        "captains",
        ("player", "span", "mat", "won", "lost", "pct_w"),
        sql="SELECT player, mat FROM captains ORDER BY mat DESC LIMIT 1",
        user_synonyms=("captain", "skipper"),
    ),
    L2Intent.CAPTAINS_WINS: _spec(
        L2Intent.CAPTAINS_WINS,
        Domain.CAPTAINS,
        "captains",
        ("player", "mat", "won", "lost", "pct_w"),
        sql="SELECT player, won FROM captains ORDER BY won DESC LIMIT 1",
    ),
    L2Intent.CAPTAINS_WIN_PCT: _spec(
        L2Intent.CAPTAINS_WIN_PCT,
        Domain.CAPTAINS,
        "captains",
        ("player", "mat", "won", "pct_w"),
        sql="SELECT player, pct_w, mat FROM captains WHERE mat >= 20 ORDER BY pct_w DESC LIMIT 1",
    ),
    L2Intent.SEASON_ORANGE_CAP: _spec(
        L2Intent.SEASON_ORANGE_CAP,
        Domain.SEASON_TRENDS,
        "batting_series",
        (
            "player",
            "mat",
            "inns",
            "runs",
            "hs",
            "ave",
            "bf",
            "sr",
            "hundreds",
            "fifties",
            "ducks",
            "fours",
            "sixes",
        ),
        sql="SELECT player, runs FROM batting_series ORDER BY runs DESC LIMIT 1",
        hints=(
            "Series batting extract has no reliable Season column. "
            "Do not filter a year that is not in the table.",
        ),
        glossary_keys=("orange_cap",),
        user_synonyms=("orange cap", "most runs in a season"),
    ),
    L2Intent.SEASON_PURPLE_CAP: _spec(
        L2Intent.SEASON_PURPLE_CAP,
        Domain.SEASON_TRENDS,
        "bowling_series",
        (
            "player",
            "mat",
            "balls",
            "overs",
            "runs",
            "wkts",
            "bbi",
            "ave",
            "econ",
            "sr",
            "four_wkts",
            "five_wkts",
        ),
        sql="SELECT player, wkts FROM bowling_series ORDER BY wkts DESC LIMIT 1",
        hints=("Series bowling extract has no reliable Season column.",),
        glossary_keys=("purple_cap",),
        user_synonyms=("purple cap", "most wickets in a season"),
    ),
    L2Intent.APPEARANCES_MATCHES: _spec(
        L2Intent.APPEARANCES_MATCHES,
        Domain.APPEARANCES,
        "appearances",
        ("player", "span", "mat", "runs", "hs", "wkts", "ct", "st"),
        sql="SELECT player, mat, span FROM appearances ORDER BY mat DESC LIMIT 1",
        hints=("Appearance-first. Detailed batting/bowling belong on career tables.",),
    ),
    L2Intent.UMPIRES_MATCHES: _spec(
        L2Intent.UMPIRES_MATCHES,
        Domain.UMPIRES,
        "umpires",
        ("umpire", "span", "matches"),
        sql="SELECT umpire, matches FROM umpires ORDER BY matches DESC LIMIT 1",
        user_synonyms=("umpire", "umpired"),
    ),
    L2Intent.CROSS_DEFAULT: _spec(
        L2Intent.CROSS_DEFAULT,
        Domain.CROSS_TABLE,
        "batting_career",
        ("player", "runs"),
        extra=(("bowling_career", ("player", "wkts")),),
        hints=("Low-confidence route; prefer clarifying the question.",),
    ),
}


def get_l2_spec(l2: L2Intent) -> L2Spec:
    return _SPECS[l2]


def default_l2_for_domain(domain: Domain) -> L2Intent:
    mapping: dict[Domain, L2Intent] = {
        Domain.BATTING_CAREER: L2Intent.BATTING_CAREER_VOLUME,
        Domain.BATTING_INNINGS: L2Intent.BATTING_INNINGS_HIGH_SCORE,
        Domain.BOWLING_CAREER: L2Intent.BOWLING_CAREER_WICKETS,
        Domain.BOWLING_INNINGS: L2Intent.BOWLING_INNINGS_BEST_FIGURES,
        Domain.PARTNERSHIPS: L2Intent.PARTNERSHIPS_HIGHEST,
        Domain.TEAM_RESULTS: L2Intent.TEAM_RESULTS_WINS,
        Domain.CAPTAINS: L2Intent.CAPTAINS_MATCHES,
        Domain.FIELDING: L2Intent.FIELDING_CATCHES,
        Domain.KEEPING: L2Intent.KEEPING_DISMISSALS,
        Domain.SEASON_TRENDS: L2Intent.SEASON_ORANGE_CAP,
        Domain.APPEARANCES: L2Intent.APPEARANCES_MATCHES,
        Domain.UMPIRES: L2Intent.UMPIRES_MATCHES,
        Domain.CROSS_TABLE: L2Intent.CROSS_DEFAULT,
    }
    return mapping.get(domain, L2Intent.CROSS_DEFAULT)


def spec_table_names(spec: L2Spec) -> tuple[str, ...]:
    extras = tuple(name for name, _cols in spec.extra_table_columns)
    return (spec.primary_table, *extras)


def iter_l2_specs() -> list[L2Spec]:
    return list(_SPECS.values())


def all_manifest_tables() -> frozenset[str]:
    names: set[str] = set()
    for spec in _SPECS.values():
        names.update(spec_table_names(spec))
    return frozenset(names)
