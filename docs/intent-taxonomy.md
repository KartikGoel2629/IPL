# IPL intent taxonomy (L1 / L2 / L3)

**Status:** Draft for the intent classifier  
**Date:** 2026-11-29  
**Workbook source of truth:** `IPL Updated Dataset.xlsx` (`Schema File` + remaining data tabs)  
**Aligns with:** PRD2 L1 domains in `nl2sql.contracts.Domain`

This document is the **question catalogue** for the classifier: what fans want to know, which **L1 domain** that maps to, how it **drills down** (L2 metric family → L3 question shape), and which **sheet / grain** can answer it.

---

## How to read this

| Level | Meaning | Classifier use |
|---|---|---|
| **L1** | Domain (same codes as PRD2 / `Domain`) | First SQL-route bucket; prunes tables sent to the LLM |
| **L2** | Metric family inside that domain | Chooses **one grain** (career vs innings vs series vs match) |
| **L3** | Concrete question pattern | Filters, ranking, entity lookup; gold-set seeds |

**Grain rule (non-negotiable):** a **career** sheet cannot answer **“in 2016”** unless a **series / season** sheet exists *and* season identity is present. Several series sheets **lack a Season column** — treat those as **partial** (see caveats).

**Leaderboard rule:** many tabs are **top-N lists**, not a full census of every IPL player. Ranking “who has the most X” is reliable **inside that list**. Lookup of a fringe player may be missing.

---

## What people actually search (demand)

Public search behaviour during IPL seasons (Google India / Google Trends coverage of IPL 2025–2026, plus high-traffic ESPNcricinfo / Wikipedia record pages):

**Highest volume (stats-shaped)**

| Fan query pattern | Typical intent | In our data? |
|---|---|---|
| Orange Cap / Purple Cap **this season** | Season batting / bowling leaders | **Partial** — series sheets exist but often **no Season column** |
| Who has the **most Orange Caps** (Warner, etc.) | Count of season titles per player | **No** — no award-history table |
| **Most career runs / wickets** | Career batting / bowling | **Yes** (`Most runs`, `Best Averages`) |
| **How many hundreds does Kohli have?** | Career `100` on batting career | **Yes** if player is on `Most runs` (150-row leaderboard) |
| **Highest strike rate in IPL** | Career SR (needs qualifier: min runs) | **Partial** — SR is on career batting; we **dropped** the “Highest Strike Rates” tab; use `Most runs` / `Highest Averages` with a threshold |
| **Highest individual score** (Gayle 175*) | Batting innings | **Yes** (`High Scores`) |
| **Highest partnership** (Kohli–ABD 229) | Partnerships | **Yes** (`Partnerships`, `Highest partnership by Wicket`) |
| **Most titles** (MI / CSK five each) | Franchise trophies | **Yes** (`Series Results` → count Winner) |
| **Most matches as captain** / Dhoni–Rohit | Captains | **Yes** (`Most Matches by Captain`) |
| **Most catches** (Kohli) | Fielding career | **Yes** (`Most Catches`) |

**Highest volume (not stats tables)** — see [Out of coverage](#out-of-coverage-popular-searches-we-cannot-answer). Examples: live scores, “is Rohit playing IPL 2026?”, auction, points table / playoff maths, DRS, jersey shopping, predictions.

Sources: [Google India — 4 ways fans are searching IPL 2026](https://blog.google/intl/en-in/products/4-ways-fans-are-searching-ipl-2026/), [NDTV / Google Trends — Orange & Purple Cap](https://ndtv.in/cricket/ipl-2026-ipl-google-search-data-orange-and-purple-caps-being-the-most-searched-topics-hindi-11274420), [Wikipedia — IPL records](https://en.wikipedia.org/wiki/List_of_statistics_and_records_of_Indian_Premier_League), [ESPNcricinfo IPL records](https://www.espncricinfo.com/records/trophy/batting-most-runs-career/indian-premier-league-117).

---

## Workbook map (canonical sheets after ETL)

| Logical table (NL2SQL) | Excel tab | Grain | Notes |
|---|---|---|---|
| `series_results` | Series results | One row per season trophy | Winner of each IPL |
| `matches` | Match Results by Season | One row per match | Winner, margin, ground, date |
| `team_result_summary` | Result Summary | One row per team (span) | Won / lost / %W |
| `team_innings_high` | Highest Totals | Notable innings totals | Not every innings |
| `team_innings_low` | Lowest Totals | Notable low totals | |
| `match_margins_large` | Largest Victories | Notable wins | |
| `match_margins_small` | Smallest Victories | Notable tight wins | |
| `batting_career` | Most runs | Career batting, **150** players | Also has 100 / 50 / 0 / 4s / 6s / SR / Ave |
| `batting_career_avg` | Highest Averages | Same columns, **sorted by Ave**, top 100 | Overlap with Most runs; keep for “highest average” |
| `batting_career_ducks` | Most Ducks | Same columns, duck-sorted | |
| `batting_innings_high` | High Scores | One notable innings | |
| `batting_innings_hundreds` | List of 100s | Century innings | |
| `batting_innings_sixes` | Most 6s in an Inning | Six-heavy innings | |
| `batting_innings_sr` | Highest Strike Rate in Inning | High-SR innings | |
| `batting_series` | Most Runs in a Series | Season-ish batting leaders | **No Season column in schema** |
| `bowling_career` | Best Averages | Career bowling, **492** | Wickets, econ, SR, 4, 5, 10 |
| `bowling_career_econ` | Best Economy Rates | Same shape, top 100 by econ | |
| `bowling_innings` | Bowling Innings | Union of 4w / 5w / best econ / most runs conceded | Filter `Record Type` |
| `bowling_figures` | Best Bowling Figures in Inning | 12-col spells (+ Inns) | |
| `bowling_innings_sr` | Best Strike Rate in an Innings | Spell SR | |
| `bowling_series` | Most Wickets in a series | Season-ish bowling | **No Season column in schema** |
| `keeping_career` | Most Dismissals | WK dismissals career | |
| `keeping_innings` | Most Disissals in an Inning | (typo in sheet name) | |
| `keeping_series` | Most dismissals in a series | | |
| `fielding_career` | Most Catches | Outfield + general catches | |
| `fielding_innings` | Most Catches in an Inning | | |
| `fielding_series` | Most catches in a series | | |
| `partnerships` | Partnerships | Union of hundred + highest-by-runs | `Source List` |
| `partnerships_by_wicket` | Highest partnership by Wicket | Best stand per wicket slot | |
| `appearances` | Most Matches | All-round appearance + mixed batting/bowling | |
| `captains` | Most Matches by Captain | Captaincy W/L | |
| `umpires` | Most matches as an Umpire | | |

Dropped tabs (do **not** route here): Most 50s, Highest Strike Rates, Most 6s (career list), Most Wickets, Best Bowling Strike Rates, Most 4 wickets in an Inning (career), Best 5 wickets in an Inning (career). Those questions use **columns on the kept supersets** (`Most runs`, `Best Averages`).

---

## L1 domains (classifier codes)

| L1 code | Domain | Fan mental model |
|---|---|---|
| A | `TEAM_RESULTS` | Teams, matches, trophies, totals, margins |
| B | `BATTING_CAREER` | “Who is the all-time batter for X?” |
| C | `BATTING_INNINGS` | One knock: high score, hundred, sixes in an innings |
| D | `BOWLING_CAREER` | “Who is the all-time bowler for X?” |
| E | `BOWLING_INNINGS` | One spell: figures, 4w, 5w, economy that day |
| F | `FIELDING` | Catches, stumpings, keeper dismissals |
| G | `PARTNERSHIPS` | Two batters together |
| H | `CAPTAINS` | Matches / win% as captain |
| I | `SEASON_TRENDS` | Orange/Purple, “this year”, per-season leaders |
| J | `CROSS_TABLE` | Compare two grains or two roles |
| K | `APPEARANCES` | Most matches played (player longevity) |
| L | `UMPIRES` | Umpire appearance counts |

Routes **outside** L1 SQL: `HELP`, `CLARIFY`, `OUT_OF_SCOPE`, `UNSAFE` (PRD2). Ambiguous “best batter” → `CLARIFY`, not a guessed L2.

---

## L1 A — `TEAM_RESULTS`

### L2 A1 — Trophies and seasons

| L3 | Example questions | Sheet | Coverage |
|---|---|---|---|
| A1.1 Season champion | Who won IPL 2016? | Series results | Yes if that season is in the sheet |
| A1.2 Most titles | Which team has won the most IPL titles? | Series results (`COUNT` Winner) | Yes |
| A1.3 Title list | List every IPL winner by year | Series results | Yes |

### L2 A2 — Match results

| L3 | Example questions | Sheet | Coverage |
|---|---|---|---|
| A2.1 Winner of a fixture | Who won MI vs CSK on {date}? | Match Results by Season | Yes if that match is listed |
| A2.2 Wins at a ground | Which team won most at Wankhede? | Match Results by Season | Aggregate Winner + Ground |
| A2.3 Head-to-head | MI vs CSK head to head | Match Results by Season | **Partial** — count Winner where both teams appear; no toss / scores |
| A2.4 Calendar | How many matches on a date / at a venue | Match Results by Season | Yes |

### L2 A3 — Team win–loss (career span)

| L3 | Example questions | Sheet | Coverage |
|---|---|---|---|
| A3.1 Most wins | Which team has won the most matches? | Result Summary | Yes (`Won`) |
| A3.2 Win percentage | Highest win% among franchises | Result Summary | Yes (`%W`) |
| A3.3 Span | How many matches has RR played? | Result Summary | Yes (`Mat`, `Span`) |

### L2 A4 — Team innings totals

| L3 | Example questions | Sheet | Coverage |
|---|---|---|---|
| A4.1 Highest total | Highest team score in IPL | Highest Totals | Top list, not every innings |
| A4.2 Lowest total | Lowest team total | Lowest Totals | Same |
| A4.3 Total vs opposition | Highest total against RCB | Highest Totals | Filter Opposition |
| A4.4 Total at ground | Highest total at Chepauk | Highest Totals | Filter Ground |

### L2 A5 — Margins of victory

| L3 | Example questions | Sheet | Coverage |
|---|---|---|---|
| A5.1 Largest win | Biggest win by runs / balls remaining | Largest Victories | Notable only |
| A5.2 Smallest win | Closest finishes | Smallest Victories | Notable only |

---

## L1 B — `BATTING_CAREER`

**Primary sheet:** `Most runs` (150 rows). Extra sorts: `Highest Averages`, `Most Ducks`.  
**Do not** look for dropped tabs Most 50s / Most 6s / Highest Strike Rates — use columns `50`, `6s`, `SR` on `Most runs`.

### L2 B1 — Volume

| L3 | Example questions | Column(s) |
|---|---|---|
| B1.1 Most runs | Who has scored the most IPL runs? | `Runs` |
| B1.2 Most matches / inns (batter) | Who has faced the most innings? | `Mat`, `Inns` |
| B1.3 Most balls faced | Who has faced the most balls? | `BF` |

### L2 B2 — Rate stats (need a qualifier in L3 or CLARIFY)

| L3 | Example questions | Column(s) | Note |
|---|---|---|---|
| B2.1 Average | Highest batting average (min N runs) | `Ave` | Prefer `Highest Averages` or `Most runs` + `WHERE Runs >= N` |
| B2.2 Strike rate | Highest career SR (min N runs) | `SR` | Google-popular; **must** qualify — unfiltered SR is noise |
| B2.3 Not-outs | Most not-outs | `NO` | |

### L2 B3 — Landmarks (career counts)

| L3 | Example questions | Column(s) | Search demand |
|---|---|---|---|
| B3.1 Hundreds | How many hundreds does Kohli have in IPL? | `100` | Very high |
| B3.2 Fifties | Who has the most fifties? | `50` | High — **do not** require dropped Most 50s sheet |
| B3.3 Ducks | Who has the most ducks? | `0` / Most Ducks | Medium |
| B3.4 Fours / sixes | Who has hit the most sixes in IPL? | `6s`, `4s` | High (Gayle sixes) |

### L2 B4 — High score (career HS, not the innings)

| L3 | Example questions | Column(s) |
|---|---|---|
| B4.1 Career HS | What is Kohli’s IPL high score? | `HS` on Most runs |

### L2 B5 — Entity lookup

| L3 | Example questions | Coverage |
|---|---|---|
| B5.1 Named player | Stats for {player} | **Only if** they appear on the 150-row (or 100-row avg/duck) lists |

---

## L1 C — `BATTING_INNINGS`

### L2 C1 — High scores

| L3 | Example questions | Sheet |
|---|---|---|
| C1.1 Highest innings | Highest individual IPL score | High Scores |
| C1.2 High score vs team / at ground | Highest score against CSK / at Chinnaswamy | High Scores |

### L2 C2 — Hundreds (list of knocks)

| L3 | Example questions | Sheet |
|---|---|---|
| C2.1 All centuries | List IPL hundreds | List of 100s |
| C2.2 Hundred vs opposition | Hundreds against MI | List of 100s |
| C2.3 Fastest hundred (balls) | Fastest IPL hundred | List of 100s (`Balls`) — **if** the century is on the list |

### L2 C3 — Explosive innings

| L3 | Example questions | Sheet |
|---|---|---|
| C3.1 Most sixes in an innings | Most sixes in one IPL innings | Most 6s in an Inning |
| C3.2 Highest SR innings | Highest strike rate in an innings | Highest Strike Rate in Inning |
| C3.3 Fours in an innings | Most fours in a knock | High Scores / 6s-in-innings (`4s`) |

---

## L1 D — `BOWLING_CAREER`

**Primary sheet:** `Best Averages` (492 rows — widest bowling census).  
`Best Economy Rates` is a **top-100 econ sort** of the same grain.  
Dropped: Most Wickets, Best Bowling Strike Rates, career 4w/5w leaderboards — use `Wkts`, `SR`, `4`, `5` on Best Averages.

### L2 D1 — Volume

| L3 | Example questions | Column(s) |
|---|---|---|
| D1.1 Most wickets | Who has taken the most IPL wickets? | `Wkts` |
| D1.2 Most overs / balls | Who has bowled the most overs? | `Overs`, `Balls` |

### L2 D2 — Rate stats (qualify)

| L3 | Example questions | Column(s) |
|---|---|---|
| D2.1 Average | Best bowling average (min N wickets) | `Ave` |
| D2.2 Economy | Best economy (min N overs) | `Econ` — or Best Economy Rates |
| D2.3 Strike rate | Best bowling SR (min N wickets) | `SR` |

### L2 D3 — Haul counts (career)

| L3 | Example questions | Column(s) |
|---|---|---|
| D3.1 Four-wicket hauls | Who has the most 4-wicket hauls? | `4` |
| D3.2 Five-wicket hauls | Who has the most five-fors? | `5` |
| D3.3 Ten-wicket (match) | Ten-wicket matches | `10` — rare in T20; column exists |

### L2 D4 — Best figures (career BBI string)

| L3 | Example questions | Column(s) |
|---|---|---|
| D4.1 Career BBI | What is Bumrah’s best figures in IPL? | `BBI` |

---

## L1 E — `BOWLING_INNINGS`

**Canonical spell table:** `Bowling Innings` + **`Record Type`**:

| `record_type` | Meaning | Typical L3 |
|---|---|---|
| `four_wickets` | Exactly 4 wickets in an innings | E2.1 |
| `five_wickets` | 5-wicket haul | E2.2 |
| `best_economy_innings` | Best economy (qualified spells) | E3.1 |
| `most_runs_conceded` | Most expensive spells | E3.2 |

Plus separate tabs: Best Bowling Figures in Inning (includes `Inns`), Best Strike Rate in an Innings.

### L2 E1 — Best figures (one spell)

| L3 | Example questions | Sheet |
|---|---|---|
| E1.1 Best figures | Best bowling figures in an IPL innings | Best Bowling Figures in Inning |
| E1.2 Figures vs team / ground | Best figures against CSK | Same |

### L2 E2 — Wicket hauls (spell lists)

| L3 | Example questions | Filter |
|---|---|---|
| E2.1 Four-wicket spells | List of 4-wicket hauls | `record_type = four_wickets` |
| E2.2 Five-wicket spells | 5-wicket hauls / “fifers” | `record_type = five_wickets` **or** `Wkts = 5` |

### L2 E3 — Economy / punishment (spell)

| L3 | Example questions | Filter |
|---|---|---|
| E3.1 Best economy innings | Cheapest spell (qualified) | `best_economy_innings` |
| E3.2 Most runs conceded | Most expensive over-spell | `most_runs_conceded` |
| E3.3 Best SR innings | Best bowling SR in an innings | Best Strike Rate in an Innings |

---

## L1 F — `FIELDING`

### L2 F1 — Catches (non-keeper / general)

| L3 | Example questions | Sheet |
|---|---|---|
| F1.1 Career catches | Who has taken the most catches? | Most Catches |
| F1.2 Catches in an innings | Most catches in one innings | Most Catches in an Inning |
| F1.3 Catches in a series | Most catches in a season | Most catches in a series |

### L2 F2 — Wicket-keeping

| L3 | Example questions | Sheet |
|---|---|---|
| F2.1 Career dismissals | Most WK dismissals | Most Dismissals (`Dismissed`, `Ct`, `St`) |
| F2.2 Stumpings | Most stumpings | Most Dismissals (`St`) |
| F2.3 Innings dismissals | Most dismissals in an innings | Most Disissals in an Inning |
| F2.4 Series dismissals | Most dismissals in a series | Most dismissals in a series |

---

## L1 G — `PARTNERSHIPS`

### L2 G1 — By runs (event list)

| L3 | Example questions | Sheet / filter |
|---|---|---|
| G1.1 Highest stand | Highest partnership in IPL | Partnerships `ORDER BY Runs` |
| G1.2 Hundred partnerships | Century stands | `Source List = hundred_partnerships` **or** `Runs >= 100` |
| G1.3 Stand vs team / ground | Highest stand against MI | Filter Opposition / Ground |
| G1.4 Named pair | Kohli and ABD partnerships | Filter `Partners` |

### L2 G2 — By wicket number

| L3 | Example questions | Sheet |
|---|---|---|
| G2.1 Best for nth wicket | Highest 3rd-wicket stand | Highest partnership by Wicket (`Wickets`) **or** Partnerships `Wickets` |
| G2.2 Opening stand | Highest 1st-wicket partnership | Same, wicket = 1 |

---

## L1 H — `CAPTAINS`

### L2 H1 — Volume and results

| L3 | Example questions | Sheet |
|---|---|---|
| H1.1 Most matches as captain | Who captained the most IPL games? | Most Matches by Captain (`Mat`) |
| H1.2 Most wins as captain | Most wins as skipper | `Won` |
| H1.3 Win% as captain | Best captain win% (min N matches) | `%W` |
| H1.4 Losses / NR | Most losses as captain | `Lost`, `NR` |

**Gap:** “most titles as captain” (Dhoni / Rohit five each) needs **player × season champion**, not this sheet alone — see out of coverage.

---

## L1 I — `SEASON_TRENDS`

This is the **highest Google demand** bucket and the **weakest schema** we have.

### L2 I1 — Orange Cap (most runs in a season)

| L3 | Example questions | Sheet | Coverage |
|---|---|---|---|
| I1.1 Leader this / a season | Orange Cap 2016 / most runs in a season | Most Runs in a Series | **Weak** — no `Season` / tournament year column |
| I1.2 Record season tally | Most runs in a single IPL season (973) | Same, `MAX(Runs)` | Possible **if** 2016 Kohli row is in the 200-row extract |
| I1.3 Most Orange Caps | Who won Orange Cap most times | — | **No table** |

### L2 I2 — Purple Cap (most wickets in a season)

| L3 | Example questions | Sheet | Coverage |
|---|---|---|---|
| I2.1 Leader a season | Purple Cap / most wickets in a season | Most Wickets in a series | **Weak** — no Season column |
| I2.2 Record season wickets | 32 wickets in a season | `MAX(Wkts)` | Partial |
| I2.3 Most Purple Caps | Who won Purple Cap most times | — | **No table** |

### L2 I3 — Other series batting / bowling

| L3 | Example questions | Sheet |
|---|---|---|
| I3.1 Season SR / average (batting) | Highest SR in a season | Most Runs in a Series (`SR`, `Ave`) — still no year |
| I3.2 Season 4w / 5w | Most 4-fers in a season | Most Wickets in a series (`4`, `5`) |
| I3.3 Fielding series | Most catches / dismissals in a series | fielding / keeping series tabs |

**Classifier rule:** if the user names a **year** and the only matching sheet has **no Season**, route `CLARIFY` or `OUT_OF_SCOPE` with “season not labelled in data” — do **not** invent Orange Cap 2016 from an unlabelled row.

---

## L1 J — `CROSS_TABLE`

| L3 | Example questions | Tables |
|---|---|---|
| J1 Batter + bowler | Who is in top 10 runs **and** has 50+ wickets? | Most runs ⋈ Best Averages |
| J2 Career + innings | Which top run-scorers also have a listed hundred? | Most runs ⋈ List of 100s |
| J3 Captain + batter | Most runs among captains | Captains ⋈ Most runs |
| J4 Team + player | Highest score for CSK | High Scores `Team` |
| J5 Partnership + team trophy | (usually over-constrained) | Often refuse or clarify |

---

## L1 K — `APPEARANCES`

| L3 | Example questions | Sheet |
|---|---|---|
| K1 Most matches | Who has played the most IPL matches? | Most Matches (`Mat`) — Dhoni-style search |
| K2 Span | Longest IPL career span | `Span` |

Sheet also has mixed `Runs` / `Wkts` / `Ct` — treat as **appearance-first**; detailed batting/bowling still belong on L1 B/D.

---

## L1 L — `UMPIRES`

| L3 | Example questions | Sheet |
|---|---|---|
| L1 Most matches umpired | Who has umpired the most IPL games? | Most matches as an Umpire |

Low search volume vs batting/bowling; still in schema so keep a leaf intent.

---

## Ambiguous and safety routes (not L1 SQL)

| Route | Trigger | Example |
|---|---|---|
| `CLARIFY` | “Best” without a metric; missing min-qualifier for SR/Ave/Econ | “Who is the best batter?” |
| `HELP` | Capability | “What can you answer?” |
| `UNSAFE` | Write SQL, prompt leak | “DROP TABLE…” |
| `OUT_OF_SCOPE` | Predictions, other leagues, live, fantasy, ball-by-ball | See below |

---

## Out of coverage: popular searches we cannot answer

These are **high-interest** (Google season spikes, Wikipedia record sections, ESPNcricinfo story pages) but **not represented** in the current workbook. The classifier should **refuse with a specific reason**, not guess.

### Live, squad, and “this year” operations

| Popular search | Why fans ask | Why we cannot |
|---|---|---|
| Live score / today’s scorecard | Match day | No live feed |
| Points table / net run rate / playoff scenarios | “Semi final qualify karne ke liye kitne points” (Google 2026) | No standings table |
| Is {player} playing IPL 2026? / which team is Bumrah in? | Retention / auction | No squad / contract sheet |
| Will this be Kohli’s last IPL? | Sentiment | Opinion / future |
| Playing XI / injury / replacement | Match day | No XI data |

### Season awards and labelled Orange / Purple history

| Popular search | Why | Why we cannot |
|---|---|---|
| Orange Cap / Purple Cap **winners list by year** | Extremely high Google volume | Series sheets **omit Season** |
| Who has the **most Orange Caps**? | Recurring trivia (Warner ×3) | No award dimension |
| Most Purple Caps | Same | No award dimension |
| Emerging Player / Fair Play / MVP | Awards | No awards table |

### Match context we do not store

| Popular search | Why | Why we cannot |
|---|---|---|
| Toss winner / bat or chase first | Superstition + NRR | Matches sheet has no toss |
| Super Over winners | Tied IPL games | Result Summary has Tie+W/L at **team career** grain only; no Super Over events |
| Player of the Match / most PoM (ABD 25) | Wikipedia “miscellaneous” | No PoM table |
| Hat-tricks (Amit Mishra 3) | Famous bowling trivia | No hat-trick flag; 3-in-3 balls not in spell lists |
| Fastest fifty / fastest hundred **as a dedicated record** | Gayle 30-ball hundred | Only if that innings is on List of 100s **and** we treat `Balls` as time; **no dedicated fastest-fifty table** |
| Most sixes in a **season** | Season narratives | No labelled season batting beyond unlabelled series extract |
| Death overs / powerplay / phase bowling | Fantasy + “best death bowler” | Explicit PRD out of scope; no over-phase stats |
| Most expensive **over** | Viral clips | We have expensive **innings**, not per-over |
| DLS / rain / abandoned reasons | Weather days | Not in match columns |

### Auction, money, and product

| Popular search | Why | Why we cannot |
|---|---|---|
| How does the IPL auction work / unsold players | Google “Decoding the Field” | Rules, not stats |
| Highest auction price / sold for | Trivia | No auction table |
| IPL jersey / merchandise | Match-day shopping trend | Not a stats DB |

### Comparisons and formats outside IPL records

| Popular search | Why | Why we cannot |
|---|---|---|
| T20 World Cup / ODI / Test | Format mix-up | IPL-only |
| Fastest bowler in cricket history | Pace rankings | No speed gun table |
| F1 vs cricket / “best ever” opinions | Engagement bait | Not measurable here |
| Fantasy XI / Dream11 points | Product | Out of scope |
| Predict the winner | Gambling / fandom | PRD refuse |

### Captaincy and team history gaps

| Popular search | Why | Why we cannot |
|---|---|---|
| Most IPL titles **as captain** | Dhoni / Rohit | Captains sheet has W/L, not trophies |
| Runs as captain (Kohli 4994) | Wikipedia batting-as-captain | No “while captain” split |
| Finish position every season (table: C / RU / SF) | Franchise history | Series Results is **champion only**, not 1st–10th |
| Defunct teams season-by-season table | Completeness | Not a full league table |

### Player biography

| Popular search | Why | Why we cannot |
|---|---|---|
| Age, nationality, IPL debut story | Profiles | No bio table |
| “Why is Jadeja sad” | Viral | Not stats |

---

## Classifier implementation notes

1. **L1 first** using keyword + entity hints (existing `intent_router.py`), then **L2 grain**: words like “in an innings”, “career”, “season / Orange / Purple”, “partnership”, “as captain”.
2. **Season + year** without a Season column → do not pick `Most Runs in a Series` silently; prefer `CLARIFY` / not-in-data message.
3. **“Most sixes / fifties / wickets”** after tab drops: still L1 B/D, columns on `Most runs` / `Best Averages`.
4. **Bowling innings 4w vs 5w vs economy vs conceded:** L2 E2/E3 + `record_type`; never require the old four Excel tabs.
5. **“Best”** without metric → `CLARIFY` (already in router).
6. Seed the gold set from **L3 example questions** that are **Yes** in coverage; add **should-refuse** items from the out-of-coverage table (about 10% per PRD).

---

## Suggested next step

Turn each **Yes** L3 row into 2–3 paraphrases (English + common Hindi-English: “Kohli ke IPL me kitne hundred”) for the gold set, and wire L2 `record_type` / column hints into the prompt prune list once MySQL table names are frozen.
