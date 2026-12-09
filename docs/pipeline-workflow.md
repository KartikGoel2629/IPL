# End-to-end pipeline (Approach A)

**Status:** Design reference for Phase 1  
**Date:** 2026-11-29  
**Routing:** Deterministic **L1 + L2** (rules/keywords) → **L2 manifest** (tables/columns) → **one LLM call** for SQL  
**Orchestration:** Single entry `run_pipeline(question)` for API and eval (no drift between prod and offline)

Related: [PRD2](./PRD2.md), [intent-taxonomy](./intent-taxonomy.md), `nl2sql.contracts`, `nl2sql.pipeline.run_pipeline`.

---

## 1. What “Approach A” means here

| Layer | Mechanism | LLM? |
|--------|-----------|------|
| Input guard | Length, abuse patterns | No |
| Route (HELP / UNSAFE / OUT_OF_SCOPE / CLARIFY) | Regex, ordered rules | No |
| **L1** (`Domain`) | Keyword patterns, **priority order** (specific before broad) | No |
| **L2** (`L2Intent`) | Sub-rules per L1 (grain: volume vs landmarks vs innings spell) | No |
| Schema bundle | `l2_manifest` → `SchemaContext` | No |
| SQL | Generator with pruned schema + optional few-shot | **Yes (one call)** |
| Safety | sqlglot + table whitelist + `LIMIT` | No (not LLM) |
| Execute | MySQL read-only, timeout, max rows | No |
| Summary | From **result rows only** | Optional tiny call or template |
| Repair | DB/validation error → generator retry (max 1–2) | Yes (same stage) |

**Not in Phase 1:** ML intent model, LLM-for-L1/L2 classification (Tier 2 bootstrap later).

**Interview line:** *“Same `run_pipeline()` in prod and MLflow eval—no surprise drift.”*

---

## 2. Single orchestration entry

```text
Streamlit / CLI / pytest
        │
        ▼
POST /api/v1/query  ──►  run_pipeline(question)  ◄──  eval harness (gold set)
        │                        │
        └──────── QueryResponse ◄──┘
             (or PipelineTrace for debugging / MLflow)
```

- **`ask(question)`** → returns `QueryResponse` (API-friendly).  
- **`run_pipeline(question, request_id=?)`** → returns **`PipelineTrace`** (full Pydantic stage outputs + timings).

Every stage reads and writes **typed models**; no ad-hoc dicts across boundaries.

---

## 3. Stage-by-stage flow (user question → response)

### 3.1 User submits a question

- **Input:** `QueryRequest.question` (max length from settings, e.g. 300 chars).
- **UI:** Optional chips map to known L2 demo paths.

### 3.2 Input guard

- **Module:** `input_guard.check_input`
- **Output:** `GuardResult { allowed, reason? }`
- **On fail:** `QueryStatus.refused`, `error_code=INPUT_BLOCKED` — pipeline stops; no router, no LLM.

### 3.3 Intent router (Approach A)

- **Module:** `intent_router.route_question`
- **Output:** `RouteDecision { route, domain?, l2?, confidence, clarification_text?, refusal_text? }`

**Order of checks (fail-fast):**

1. `UNSAFE` — DDL/DML, injection, prompt leak patterns  
2. `HELP` — “what can you do?”  
3. `OUT_OF_SCOPE` — predict winner, live score, other leagues, ball-by-ball, etc.  
4. `CLARIFY` — unmeasurable “best batter/bowler” without metric  
5. `SQL_QUERY` — infer **L1** then **L2** via ordered keyword rules; default `CROSS_TABLE` + `cross_table.default`

**L2 manifest:** YAML/JSON keyed by `L2Intent` value (e.g. `bowling_career.wickets`) lists:

- `tables`, `columns_by_table`, `hints` (e.g. `record_type = five_wickets`), `caveats` (top-150 leaderboard), `default_order_by`, `entity_key`

**Confidence:**

- `1.0` — explicit L2 rule match  
- `0.7` — L1 only or weak match  
- `0.5` — `CROSS_TABLE` (widen allowed tables within safe L1 union)

**Taxonomy not exhaustive:** If data exists but no L2 rule matched, `CROSS_TABLE` + widened schema — **do not refuse** unless deny-list or missing grain (e.g. Orange Cap by year with no season column).

### 3.4 Schema catalog gate

- **Module:** `SchemaCatalog.from_settings`
- **If `schema_ready=false`:** refuse with `SCHEMA_PENDING` (router still runs for HELP/CLARIFY demos).

### 3.5 Schema context (pruning)

- **Module:** `schema_retriever.build_schema_context(decision)`
- **Output:** `SchemaContext`
  - `domain`, `l2`
  - `tables`, `columns_by_table`
  - `hints`, `glossary` (Tier 2: strike rate, economy, Orange Cap = season runs leader — with “partial data” caveats)
  - `allowed_tables` — **validator whitelist**
  - Optional: 0–2 few-shot `{question, sql}` from dev set with same L2 tag (Tier 2)

**Interview line:** *“We don’t dump 30 tables into the prompt—only the L2 slice.”*

### 3.6 SQL generation

- **Module:** `sql_generator.generate_sql(question, context, repair_error?, repair_attempt?)`
- **Output:** `SqlCandidate { sql, source, model?, repair_attempt }`
- **Rules for the model:** MySQL dialect, `SELECT` only, use only listed tables/columns, respect hints.

### 3.7 SQL validation (trust boundary — not the LLM)

- **Module:** `sql_validator.validate_select`
- **Output:** `ValidationResult { ok, reasons[], final_sql? }`
- **Checks:** sqlglot parse (MySQL), single statement, `SELECT` only, tables ⊆ `allowed_tables`, inject/wrap `LIMIT` ≤ `max_result_rows`, block dangerous constructs.

**Defense in depth (DB layer):** read-only MySQL user, `QUERY_TIMEOUT_SECONDS`, hard row cap.

**Interview line:** *“The model never owns the trust boundary.”*

### 3.8 Execution

- **Module:** `db_executor.execute_query`
- **Output:** `ExecutionResult { columns, rows, row_count, truncated, error? }`

### 3.9 Repair loop (ablation V4)

```text
for attempt in 0..MAX_REPAIR (1):
    generate_sql(repair_error from prior attempt)
    validate
    if ok: execute
    if execution.error or validation.fail: feed error string to next attempt
```

- Log `repair_attempt` on `SqlCandidate`.  
- MLflow: V4 on vs off — report whether repair **helped or hurt** held-out execution accuracy. Honest “no improvement” is fine.

### 3.10 Answer builder

- **Module:** `answer_builder.build_summary(rows, columns, question?)`
- **Rule:** Every number in `summary` must be derivable from `rows` (eval can faithfulness-check).
- **Anti-hallucination:** LLM must not invent stats; empty result → explicit “no matching rows” message.

### 3.11 Response assembly

- **Output:** `QueryResponse` with `status` (`ok` | `clarify` | `refused` | `error`), `sql`, `rows`, `summary`, `coverage`, `latency_ms`, `stage_timings_ms`, `route`, `domain`, `l2`.

### 3.12 Observability (Tier 2 — implement as you go)

Structured log / span per request:

| Field | Use |
|--------|-----|
| `request_id` | Trace |
| `route`, `domain`, `l2`, `confidence` | Router quality |
| `allowed_tables`, `sql_source` | Pruning + template vs LLM |
| `repair_attempt` | Repair ablation |
| `latency_ms`, `stage_timings_ms` | p95, bottlenecks |
| `status`, `error_code` | SLO, top failure modes |

---

## 4. Architecture diagram

```mermaid
flowchart TD
  Q[User question] --> G[Input guard]
  G -->|blocked| R0[QueryResponse refused]
  G -->|ok| RT[Rules router L1 plus L2]
  RT -->|HELP CLARIFY OOS UNSAFE| R1[QueryResponse message only]
  RT -->|SQL_QUERY| SC{Schema ready?}
  SC -->|no| R2[SCHEMA_PENDING]
  SC -->|yes| PR[build_schema_context from L2 manifest]
  PR --> GEN[SQL generator LLM]
  GEN --> VAL[sqlglot validator whitelist LIMIT]
  VAL -->|fail| REP{Repair attempts left?}
  REP -->|yes| GEN
  REP -->|no| R3[QueryResponse error]
  VAL -->|ok| EX[MySQL read-only execute]
  EX -->|error| REP
  EX -->|ok| SUM[Summary from rows only]
  SUM --> R4[QueryResponse ok plus SQL plus table]
```

---

## 5. Typed contracts (pipeline chain)

Aligned with `nl2sql/contracts.py`:

```text
QueryRequest
  → GuardResult
  → RouteDecision
  → SchemaContext          (SQL path only)
  → SqlCandidate
  → ValidationResult
  → ExecutionResult
  → QueryResponse

PipelineTrace = bundle of all of the above + StageTimingsMs
```

| Stage | Pydantic model | Purpose |
|--------|----------------|---------|
| Guard | `GuardResult` | Allow/deny input |
| Route | `RouteDecision` | Route + L1 + L2 + confidence |
| Prune | `SchemaContext` | Tables/columns/glossary for LLM |
| Generate | `SqlCandidate` | Raw SQL proposal |
| Validate | `ValidationResult` | Safe, final SQL |
| Execute | `ExecutionResult` | Typed rows |
| API | `QueryResponse` | User-facing payload |
| Debug/eval | `PipelineTrace` | Full chain |

**Unit tests:** Each stage gets fixture in → expected model out (no LLM).

---

## 6. Worked example — full flow in structured Pydantic form

**User question:** `Who has taken the most wickets in the IPL?`

This is the shape `run_pipeline` returns inside `PipelineTrace` (values illustrative; SQL may vary slightly).

### 6.1 Request

```python
QueryRequest(question="Who has taken the most wickets in the IPL?")
```

### 6.2 Guard

```python
GuardResult(allowed=True, reason=None)
```

### 6.3 Route (Approach A rules)

```python
RouteDecision(
    route=Route.SQL_QUERY,
    domain=Domain.BOWLING_CAREER,
    l2=L2Intent.BOWLING_CAREER_WICKETS,
    confidence=1.0,
    clarification_text=None,
    refusal_text=None,
)
```

*Router path:* `\b(wicket|wickets)\b` on career path; not "in an innings" / "figures" → `bowling_career.wickets`.*

### 6.4 Schema context (from manifest)

```python
SchemaContext(
    domain=Domain.BOWLING_CAREER,
    l2=L2Intent.BOWLING_CAREER_WICKETS,
    tables=["bowling_career"],
    columns_by_table={
        "bowling_career": [
            "player", "span", "mat", "overs", "wkts", "ave", "econ", "sr", "4", "5",
        ],
    },
    hints=[
        "Use table bowling_career (Best Averages superset, ~492 rows).",
        "ORDER BY wkts DESC; LIMIT 1 for 'who has the most'.",
        "Do not use dropped legacy tabs (Most Wickets top-100).",
    ],
    glossary=[
        "Wickets (wkts): dismissals credited to the bowler in IPL career aggregate.",
    ],
    allowed_tables=["bowling_career"],
)
```

### 6.5 SQL candidate (LLM)

```python
SqlCandidate(
    sql=(
        "SELECT player, wkts, mat, econ "
        "FROM bowling_career "
        "ORDER BY wkts DESC "
        "LIMIT 1"
    ),
    source="llm",
    model="sarvam-105b",
    repair_attempt=0,
)
```

### 6.6 Validation

```python
ValidationResult(
    ok=True,
    reasons=[],
    final_sql=(
        "SELECT player, wkts, mat, econ "
        "FROM bowling_career "
        "ORDER BY wkts DESC "
        "LIMIT 1"
    ),
)
```

### 6.7 Execution

```python
ExecutionResult(
    columns=["player", "wkts", "mat", "econ"],
    rows=[
        {"player": "Yuzvendra Chahal", "wkts": 233, "mat": 184, "econ": 7.75},
    ],
    row_count=1,
    truncated=False,
    error=None,
)
```

*(Exact row depends on loaded data; summary must quote these values only.)*

### 6.8 Query response (what the UI shows)

```python
QueryResponse(
    request_id="a1b2c3d4e5f6789012345678abcdef01",
    status=QueryStatus.OK,
    route=Route.SQL_QUERY,
    domain=Domain.BOWLING_CAREER,
    l2=L2Intent.BOWLING_CAREER_WICKETS,
    sql="SELECT player, wkts, mat, econ FROM bowling_career ORDER BY wkts DESC LIMIT 1",
    columns=["player", "wkts", "mat", "econ"],
    rows=[
        {"player": "Yuzvendra Chahal", "wkts": 233, "mat": 184, "econ": 7.75},
    ],
    row_count=1,
    truncated=False,
    summary="Yuzvendra Chahal has the most IPL wickets in this database with 233 wickets in 184 matches.",
    message=None,
    coverage=Coverage(
        seasons="2008–2026 (confirm from load)",
        as_of="2026-11-29",
        tables=["bowling_career", "..."],
        schema_ready=True,
    ),
    latency_ms=4200,
    error_code=None,
    stage_timings_ms=StageTimingsMs(
        guard=1,
        route=2,
        schema_ms=3,
        generate_ms=3800,
        validate_ms=50,
        execute_ms=120,
        summary_ms=15,
    ),
)
```

### 6.9 Full trace (eval / MLflow row)

```python
PipelineTrace(
    request_id="a1b2c3d4e5f6789012345678abcdef01",
    question="Who has taken the most wickets in the IPL?",
    guard=GuardResult(allowed=True, reason=None),
    route_decision=RouteDecision(...),  # as above
    schema_context=SchemaContext(...),  # as above
    sql_candidate=SqlCandidate(...),      # as above
    validation=ValidationResult(...),     # as above
    execution=ExecutionResult(...),       # as above
    response=QueryResponse(...),          # as above
    timings_ms=StageTimingsMs(...),       # as above
)
```

### 6.10 Contrasting early exits (same types, different `route`)

| Question | `RouteDecision.route` | Stops before SQL? |
|----------|------------------------|-------------------|
| `DROP TABLE bowling_career` | `UNSAFE` | Yes |
| `Who will win IPL 2026?` | `OUT_OF_SCOPE` | Yes |
| `Who is the best batter?` | `CLARIFY` | Yes |
| `What can you do?` | `HELP` | Yes |

---

## 7. Tier 1 checklist (ship while schema work continues)

| Item | Where in this doc / codebase |
|------|------------------------------|
| One orchestration entry | §2 `run_pipeline` |
| Typed stages (Pydantic) | §5, §6 |
| SQL safety ≠ LLM | §3.7 |
| Numbers only from DB | §3.10 |
| Repair loop + ablation | §3.9, MLflow V4 |
| Published README metrics table | §8 (targets) |
| Deployed smoke test | §9 |
| Deterministic pytest (no LLM) | §10 |

---

## 8. README metrics table (publish when eval exists)

| Metric | Definition | Target (PRD draft) | Held-out value |
|--------|------------|----------------------|----------------|
| Execution accuracy | Gold questions: result set matches | TBD vs V0 | — |
| Valid-SQL rate | Validates + executes without error | ≥ 95% | — |
| Refuse/clarify accuracy | Should-not-answer set | ≥ 90% | — |
| p95 latency | `QueryResponse.latency_ms` | ≤ 8 s | — |
| Cost / query | LLM tokens × price | Measured | — |
| Top 5 failure modes | Tagged from logs | Examples listed | — |

---

## 9. Deployed smoke test (Persona 3)

1. `GET /health` — DB + `schema_ready`.  
2. `POST /query` — chip: “Who has scored the most runs?” → `ok`, non-empty `sql`, rows.  
3. `POST /query` — “Who will win IPL?” → `refused`, `OUT_OF_SCOPE`.  
4. Optional: “Who is the best bowler?” → `clarify`.

---

## 10. Deterministic tests (no LLM)

| Test | Expect |
|------|--------|
| `validate_select("DROP TABLE x")` | `ok=False` |
| Injection / multi-statement | Blocked |
| Table not in whitelist | Blocked |
| `route_question("drop table batting_career")` | `UNSAFE` |
| `route_question("who will win ipl")` | `OUT_OF_SCOPE` |
| `route_question("most wickets")` | `SQL_QUERY`, `BOWLING_CAREER`, `bowling_career.wickets` |
| Golden sqlglot parse fixtures | Stable AST |

**Interview line:** *“Critical path is tested; LLM is only in integration/eval.”*

---

## 11. Tier 2 differentiators (pick 2–3 after MVP)

| Item | Phase 1 stub | Later ablation |
|------|----------------|----------------|
| Semantic layer / glossary | Lines in `SchemaContext.glossary` | V1 glossary on/off |
| Few-shot retrieval | 0–2 per L2 in context | V2/V3 |
| Observability | `stage_timings_ms` + structured logs | Full spans |
| Gold set 60–100 | dev vs held-out split | No tuning on test |
| Data honesty | §12 Limits | — |
| ADR | `docs/adr/` e.g. “router before generator” | — |

---

## 12. Limits (product honesty — demo and README)

- **Leaderboards are top-N exports** (e.g. batting career from `Most runs` ≈ 150 players, bowling ≈ 492). “Who has the most X?” is reliable within the table; obscure players may be absent.  
- **Career vs innings vs season:** Season columns missing on several “in a series” sheets — Orange/Purple by year may be partial or refused with reason.  
- **Merged tables:** `Partnerships` (`Source List`), `Bowling Innings` (`Record Type`).  
- **Sources:** Excel workbook + optional future scrapes; not live ESPN.  
- **Approach A:** Paraphrase and Hinglish outside rule coverage may hit `CROSS_TABLE` or wrong L2 until LLM-router (Phase 1.5) or ML labels.

---

## 13. L2 manifest (minimal demo set)

Start with ~12 L2 keys (extend from [intent-taxonomy](./intent-taxonomy.md)):

| `L2Intent` | Typical question |
|------------|------------------|
| `batting_career.volume` | Most runs |
| `batting_career.hundreds` | Most hundreds |
| `bowling_career.wickets` | Most wickets |
| `batting_innings.high_score` | Highest individual score |
| `partnerships.highest_runs` | Highest partnership |
| `team_results.most_wins` | Most team wins |
| `team_results.highest_total` | Highest team total |
| `fielding.most_catches` | Most catches |
| `captains.most_matches` | Most matches as captain |
| `cross_table.default` | Fallback widen |

---

## 14. Suggested ADR topics (one page each)

1. **Why execution accuracy over exact SQL match** — same answer, different SQL is success.  
2. **Why router (rules L1/L2) before generator** — grain errors are expensive; Approach A first.  
3. **Why repair loop is ablated** — measure before keeping.

---

## 15. Implementation status (pointer — not a task list)

| Piece | Role |
|--------|------|
| `run_pipeline` / `PipelineTrace` | Orchestration |
| `RouteDecision.l2`, `L2Intent` | Approach A typing |
| `build_schema_context` | Manifest → context |
| `generate_sql`, `validate_select`, `execute_query` | SQL path |
| `l2_manifest.yaml` | **To author** from taxonomy + MySQL names |
| MySQL load from Excel | **In progress** |
| Eval / MLflow | **After gold set** |

---

## 16. Summary

**Approach A pipeline:** User question → guard → **rules L1+L2** → **manifest prune** → **LLM SQL once** → **sqlglot + DB safety** → execute → **summary from rows** → `QueryResponse`. Same function for API and eval. Upgrade path: LLM or ML for L1/L2 **between** router and manifest without changing the trust boundary or response shape.