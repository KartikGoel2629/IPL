"""L2 phrase bank. First match on a *normalized* question wins (specific before broad)."""

from __future__ import annotations

from nl2sql.contracts import L2Intent

# Phrases are matched with `in` against glossary.normalize_question(text).
L2_PHRASE_RULES: tuple[tuple[L2Intent, tuple[str, ...]], ...] = (
    (
        L2Intent.KEEPING_INNINGS,
        (
            "wicketkeeper innings",
            "dismissals in an innings",
            "dismissals in an inning",
            "most dismissals in an innings",
        ),
    ),
    (
        L2Intent.KEEPING_SERIES,
        (
            "wicketkeeper series",
            "dismissals in a series",
            "dismissals in a season",
        ),
    ),
    (
        L2Intent.KEEPING_STUMPINGS,
        ("stumpings", "most stumpings", "stump"),
    ),
    (
        L2Intent.KEEPING_DISMISSALS,
        (
            "wicketkeeper",
            "keeping dismissals",
            "most dismissals",
        ),
    ),
    (
        L2Intent.UMPIRES_MATCHES,
        ("umpire", "most matches as an umpire", "umpired the most"),
    ),
    (
        L2Intent.CAPTAINS_WIN_PCT,
        ("captain win_pct", "best captain win_pct"),
    ),
    (
        L2Intent.CAPTAINS_WINS,
        ("most wins as captain", "captain wins", "wins as captain"),
    ),
    (
        L2Intent.CAPTAINS_MATCHES,
        ("captain", "matches as captain", "most matches as captain"),
    ),
    (
        L2Intent.PARTNERSHIPS_BY_WICKET,
        (
            "opening partnership",
            "by wicket",
            "1st wicket",
            "2nd wicket",
            "3rd wicket",
            "nth wicket",
            "for the wicket",
            "wicket partnership",
        ),
    ),
    (
        L2Intent.PARTNERSHIPS_HUNDREDS,
        ("hundreds partnership", "hundreds stands", "century partnership"),
    ),
    (
        L2Intent.PARTNERSHIPS_HIGHEST,
        ("partnership", "highest stand", "biggest stand"),
    ),
    (
        L2Intent.TEAM_RESULTS_CHAMPION_LIST,
        (
            "winning teams",
            "list of winners",
            "list of titles",
            "every winner",
            "all winners",
            "winners by year",
            "who won the ipl",
            "who won ipl",
        ),
    ),
    (
        L2Intent.TEAM_RESULTS_TITLES,
        ("most titles", "most ipl titles", "titles", "most championships"),
    ),
    (
        L2Intent.TEAM_RESULTS_LARGE_MARGIN,
        (
            "largest victory",
            "largest victories",
            "biggest win",
            "biggest margin",
            "largest margin",
        ),
    ),
    (
        L2Intent.TEAM_RESULTS_SMALL_MARGIN,
        (
            "smallest victory",
            "smallest victories",
            "closest finish",
            "narrowest win",
            "smallest margin",
        ),
    ),
    (
        L2Intent.TEAM_RESULTS_LOW_TOTAL,
        ("lowest total", "lowest team total", "lowest score batting"),
    ),
    (
        L2Intent.TEAM_RESULTS_HIGH_TOTAL,
        (
            "highest total",
            "highest team total",
            "highest team score",
            "team score",
        ),
    ),
    (
        L2Intent.TEAM_RESULTS_WIN_PCT,
        ("win_pct", "highest win_pct", "best win_pct among"),
    ),
    (
        L2Intent.TEAM_RESULTS_MATCHES,
        (
            "head to head",
            "head-to-head",
            "who won mi vs",
            "match results",
            "won at wankhede",
        ),
    ),
    (
        L2Intent.TEAM_RESULTS_WINS,
        (
            "won the most matches",
            "most matches won",
            "most wins",
            "team has won the most",
        ),
    ),
    (
        L2Intent.SEASON_ORANGE_CAP,
        (
            "orange cap",
            "most runs in a series",
            "most runs in a season",
            "most runs in an ipl season",
        ),
    ),
    (
        L2Intent.SEASON_PURPLE_CAP,
        (
            "purple cap",
            "most wickets in a series",
            "most wickets in a season",
        ),
    ),
    (
        L2Intent.BOWLING_INNINGS_FIVE_WICKETS,
        ("five_wickets", "5 wickets in an innings", "list of five_wickets"),
    ),
    (
        L2Intent.BOWLING_INNINGS_FOUR_WICKETS,
        ("four_wickets", "4 wickets in an innings"),
    ),
    (
        L2Intent.BOWLING_INNINGS_CONCEDED,
        ("runs conceded", "most runs conceded", "most expensive innings bowling"),
    ),
    (
        L2Intent.BOWLING_INNINGS_ECONOMY,
        ("economy innings", "best economy in an innings", "cheapest bowling innings"),
    ),
    (
        L2Intent.BOWLING_INNINGS_STRIKE_RATE,
        ("bowling strike_rate in an innings", "best bowling strike_rate innings"),
    ),
    (
        L2Intent.BOWLING_INNINGS_BEST_FIGURES,
        (
            "best bowling",
            "best figures",
            "figures",
            "best spell",
        ),
    ),
    (
        L2Intent.BATTING_INNINGS_SIXES,
        (
            "sixes in an innings",
            "sixes in an inning",
            "most sixes in an innings",
            "most 6s in an innings",
        ),
    ),
    (
        L2Intent.BATTING_INNINGS_STRIKE_RATE,
        (
            "strike_rate in an innings",
            "strike_rate in an inning",
            "highest strike_rate innings",
        ),
    ),
    (
        L2Intent.BATTING_INNINGS_HUNDREDS,
        (
            "list of hundreds",
            "list of 100s",
            "hundreds in an innings",
            "fastest hundreds",
        ),
    ),
    (
        L2Intent.BATTING_INNINGS_HIGH_SCORE,
        (
            "high score",
            "highest innings",
            "175",
            "individual high score",
        ),
    ),
    (
        L2Intent.BOWLING_CAREER_HAULS,
        (
            "most four_wickets",
            "most five_wickets",
            "career four_wickets",
            "career five_wickets",
            "most 4-wicket hauls",
            "most 5-wicket hauls",
        ),
    ),
    (
        L2Intent.BOWLING_CAREER_BBI,
        ("bbi", "career best figures", "best figures in ipl career"),
    ),
    (
        L2Intent.BOWLING_CAREER_ECONOMY,
        ("best economy", "lowest economy", "career economy"),
    ),
    (
        L2Intent.BOWLING_CAREER_RATES,
        ("bowling average", "bowling strike_rate", "best bowling average"),
    ),
    (
        L2Intent.BOWLING_CAREER_WICKETS,
        ("most wickets", "wickets", "bowler", "taken the most wickets"),
    ),
    (
        L2Intent.BATTING_CAREER_HUNDREDS,
        ("most hundreds", "how many hundreds", "hundreds does"),
    ),
    (
        L2Intent.BATTING_CAREER_FIFTIES,
        ("most fifties", "most 50s", "fifties"),
    ),
    (
        L2Intent.BATTING_CAREER_DUCKS,
        ("most ducks", "ducks"),
    ),
    (
        L2Intent.BATTING_CAREER_BOUNDARIES,
        ("most sixes", "most fours", "most 6s", "most 4s", "sixes", "fours"),
    ),
    (
        L2Intent.BATTING_CAREER_RATES,
        (
            "highest average",
            "batting average",
            "highest strike_rate",
            "career strike_rate",
        ),
    ),
    (
        L2Intent.BATTING_CAREER_HIGH_SCORE,
        ("career high score", "career hs"),
    ),
    (
        L2Intent.FIELDING_CATCHES_INNINGS,
        ("catches in an innings", "catches in an inning", "most catches in an innings"),
    ),
    (
        L2Intent.FIELDING_CATCHES_SERIES,
        ("catches in a series", "catches in a season"),
    ),
    (
        L2Intent.FIELDING_CATCHES,
        ("most catches", "catches"),
    ),
    (
        L2Intent.APPEARANCES_MATCHES,
        (
            "most matches",
            "played the most",
            "most appearances",
            "longest span",
            "most ipl matches",
        ),
    ),
    (
        L2Intent.BATTING_CAREER_VOLUME,
        (
            "most runs",
            "scored the most",
            "most ipl runs",
            "batter",
            "runs",
        ),
    ),
)
