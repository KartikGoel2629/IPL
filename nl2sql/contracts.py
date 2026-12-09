"""Pydantic contracts at every pipeline boundary (PRD §10.3, §16)."""

from __future__ import annotations

from enum import StrEnum
from typing import Any

from pydantic import BaseModel, Field


class Route(StrEnum):
    SQL_QUERY = "SQL_QUERY"
    CLARIFY = "CLARIFY"
    OUT_OF_SCOPE = "OUT_OF_SCOPE"
    UNSAFE = "UNSAFE"
    HELP = "HELP"


class Domain(StrEnum):
    TEAM_RESULTS = "TEAM_RESULTS"
    BATTING_CAREER = "BATTING_CAREER"
    BATTING_INNINGS = "BATTING_INNINGS"
    BOWLING_CAREER = "BOWLING_CAREER"
    BOWLING_INNINGS = "BOWLING_INNINGS"
    FIELDING = "FIELDING"
    KEEPING = "KEEPING"
    PARTNERSHIPS = "PARTNERSHIPS"
    CAPTAINS = "CAPTAINS"
    SEASON_TRENDS = "SEASON_TRENDS"
    APPEARANCES = "APPEARANCES"
    UMPIRES = "UMPIRES"
    CROSS_TABLE = "CROSS_TABLE"


class L2Intent(StrEnum):
    TEAM_RESULTS_TITLES = "team_results.most_titles"
    TEAM_RESULTS_CHAMPION_LIST = "team_results.champion_list"
    TEAM_RESULTS_MATCHES = "team_results.match_results"
    TEAM_RESULTS_WINS = "team_results.most_wins"
    TEAM_RESULTS_WIN_PCT = "team_results.win_pct"
    TEAM_RESULTS_HIGH_TOTAL = "team_results.highest_total"
    TEAM_RESULTS_LOW_TOTAL = "team_results.lowest_total"
    TEAM_RESULTS_LARGE_MARGIN = "team_results.largest_margin"
    TEAM_RESULTS_SMALL_MARGIN = "team_results.smallest_margin"
    BATTING_CAREER_VOLUME = "batting_career.volume"
    BATTING_CAREER_RATES = "batting_career.rates"
    BATTING_CAREER_HUNDREDS = "batting_career.hundreds"
    BATTING_CAREER_FIFTIES = "batting_career.fifties"
    BATTING_CAREER_DUCKS = "batting_career.ducks"
    BATTING_CAREER_BOUNDARIES = "batting_career.boundaries"
    BATTING_CAREER_HIGH_SCORE = "batting_career.high_score"
    BATTING_INNINGS_HIGH_SCORE = "batting_innings.high_score"
    BATTING_INNINGS_HUNDREDS = "batting_innings.hundreds"
    BATTING_INNINGS_SIXES = "batting_innings.sixes"
    BATTING_INNINGS_STRIKE_RATE = "batting_innings.strike_rate"
    BOWLING_CAREER_WICKETS = "bowling_career.wickets"
    BOWLING_CAREER_RATES = "bowling_career.rates"
    BOWLING_CAREER_ECONOMY = "bowling_career.economy"
    BOWLING_CAREER_HAULS = "bowling_career.hauls"
    BOWLING_CAREER_BBI = "bowling_career.bbi"
    BOWLING_INNINGS_BEST_FIGURES = "bowling_innings.best_figures"
    BOWLING_INNINGS_FOUR_WICKETS = "bowling_innings.four_wickets"
    BOWLING_INNINGS_FIVE_WICKETS = "bowling_innings.five_wickets"
    BOWLING_INNINGS_ECONOMY = "bowling_innings.economy"
    BOWLING_INNINGS_CONCEDED = "bowling_innings.conceded"
    BOWLING_INNINGS_STRIKE_RATE = "bowling_innings.strike_rate"
    FIELDING_CATCHES = "fielding.most_catches"
    FIELDING_CATCHES_INNINGS = "fielding.catches_innings"
    FIELDING_CATCHES_SERIES = "fielding.catches_series"
    KEEPING_DISMISSALS = "keeping.dismissals"
    KEEPING_STUMPINGS = "keeping.stumpings"
    KEEPING_INNINGS = "keeping.innings"
    KEEPING_SERIES = "keeping.series"
    PARTNERSHIPS_HIGHEST = "partnerships.highest_runs"
    PARTNERSHIPS_HUNDREDS = "partnerships.hundreds"
    PARTNERSHIPS_BY_WICKET = "partnerships.by_wicket"
    CAPTAINS_MATCHES = "captains.most_matches"
    CAPTAINS_WINS = "captains.most_wins"
    CAPTAINS_WIN_PCT = "captains.win_pct"
    SEASON_ORANGE_CAP = "season_trends.orange_cap"
    SEASON_PURPLE_CAP = "season_trends.purple_cap"
    APPEARANCES_MATCHES = "appearances.most_matches"
    UMPIRES_MATCHES = "umpires.most_matches"
    CROSS_DEFAULT = "cross_table.default"


class QueryStatus(StrEnum):
    OK = "ok"
    CLARIFY = "clarify"
    REFUSED = "refused"
    ERROR = "error"


class Outcome(StrEnum):
    """Request-path result used in logs and eval. Repair is success after a retry."""

    SUCCESS = "success"
    CLARIFY = "clarify"
    REFUSE = "refuse"
    REPAIR = "repair"
    ERROR = "error"


class GuardResult(BaseModel):
    allowed: bool
    reason: str | None = None


class RouteDecision(BaseModel):
    route: Route
    domain: Domain | None = None
    l2: L2Intent | None = None
    confidence: float = 1.0
    clarification_text: str | None = None
    refusal_text: str | None = None


class SchemaContext(BaseModel):
    """Pruned schema slice sent to the SQL generator."""

    domain: Domain
    l2: L2Intent
    tables: list[str] = Field(default_factory=list)
    columns_by_table: dict[str, list[str]] = Field(default_factory=dict)
    hints: list[str] = Field(default_factory=list)
    glossary: list[str] = Field(default_factory=list)
    allowed_tables: list[str] = Field(default_factory=list)


class SqlCandidate(BaseModel):
    sql: str
    source: str = "template"
    model: str | None = None
    repair_attempt: int = 0
    prompt_tokens: int = 0
    completion_tokens: int = 0


class StageTimingsMs(BaseModel):
    guard: int = 0
    route: int = 0
    schema_ms: int = 0
    generate_ms: int = 0
    validate_ms: int = 0
    execute_ms: int = 0
    summary_ms: int = 0


class ValidationResult(BaseModel):
    ok: bool
    reasons: list[str] = Field(default_factory=list)
    final_sql: str | None = None


class ExecutionResult(BaseModel):
    columns: list[str] = Field(default_factory=list)
    rows: list[dict[str, Any]] = Field(default_factory=list)
    row_count: int = 0
    truncated: bool = False
    error: str | None = None


class Coverage(BaseModel):
    seasons: str
    as_of: str
    tables: list[str] = Field(default_factory=list)
    schema_ready: bool = False


class QueryResponse(BaseModel):
    request_id: str
    status: QueryStatus
    route: Route | None = None
    domain: Domain | None = None
    l2: L2Intent | None = None
    sql: str | None = None
    sql_source: str | None = None
    columns: list[str] = Field(default_factory=list)
    rows: list[dict[str, Any]] = Field(default_factory=list)
    row_count: int = 0
    truncated: bool = False
    summary: str | None = None
    message: str | None = None
    coverage: Coverage
    latency_ms: int = 0
    error_code: str | None = None
    stage_timings_ms: StageTimingsMs | None = None
    outcome: Outcome | None = None
    confidence: float | None = None
    repair_attempt: int = 0
    prompt_tokens: int = 0
    completion_tokens: int = 0
    tables: list[str] = Field(default_factory=list)


class QueryRequest(BaseModel):
    question: str = Field(min_length=1, max_length=300)


class FeedbackRequest(BaseModel):
    request_id: str = Field(min_length=8, max_length=64)
    rating: str = Field(pattern="^(up|down)$")


class PipelineTrace(BaseModel):
    """Full typed trace for one question (eval / debugging / docs)."""

    request_id: str
    question: str
    guard: GuardResult
    route_decision: RouteDecision
    schema_context: SchemaContext | None = None
    sql_candidate: SqlCandidate | None = None
    validation: ValidationResult | None = None
    execution: ExecutionResult | None = None
    response: QueryResponse | None = None
    timings_ms: StageTimingsMs = Field(default_factory=StageTimingsMs)
