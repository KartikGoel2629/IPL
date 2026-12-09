---
name: documentation-and-adrs
description: Use when a non-trivial technical decision has been made and needs to be recorded (choice of library, architecture pattern, tradeoff between approaches), or when asked to "document why we did X", "write an ADR", "explain this design decision". Distinct from docstring/README generation — this produces a decision record with rationale and alternatives considered, not API reference documentation.
---

# Documentation & ADRs (Architecture Decision Records)

Capturing *why* a decision was made — not just what was built — so the reasoning survives past the person who made it.

## When to use this
- A meaningful technical choice was just made: a library, a data model, a pattern, an approach to solving a hard problem — especially if there were real alternatives considered.
- Someone asks "why did we do it this way" and there's no existing record.
- A significant tradeoff was accepted knowingly (e.g. "we chose eventual consistency here for performance, accepting X risk").

## When NOT to use this
- Routine implementation details that don't involve a real decision (e.g. "used a for loop") — not every choice deserves an ADR.
- API/function-level documentation — that belongs in docstrings, per `google-python-style.mdc`, not here.

## Process

### 1. Confirm it's decision-worthy
Ask: if someone joined the team in a year and looked at this code, would "why is it built this way and not the obvious alternative" be a real, non-obvious question? If yes, write the ADR. If the answer is self-evident from the code, skip it.

### 2. Use a consistent format
```markdown
# ADR-<number>: <short title>

**Status:** Proposed | Accepted | Superseded by ADR-<n>
**Date:** YYYY-MM-DD

## Context
What problem are we solving? What constraints existed (technical, time, team size, existing systems)?

## Decision
What did we actually decide to do? State it plainly, one or two sentences.

## Alternatives considered
- **Option A** — what it was, why it was rejected
- **Option B** — what it was, why it was rejected

## Consequences
What does this decision cost us? What does it make easier or harder later? Be honest about downsides — an ADR that only lists benefits isn't trustworthy.

## References
Links to relevant discussions, benchmarks, or prior art that informed the decision.
```

### 3. Store it consistently
- Keep ADRs in one place, e.g. `/docs/adr/0001-use-postgres-over-mongo.md`, numbered sequentially.
- Never edit an old ADR's Decision section after the fact to make it look like the original choice was better than it was — if the decision changes, write a new ADR that supersedes the old one and mark the old one's status accordingly.

### 4. Keep it short
An ADR is a decision record, not a design doc — a few paragraphs per section is normal. If it's ballooning past a page, it's probably trying to also be a spec (see `spec-driven-development` instead).

## Output
Produce the ADR as a markdown file at the appropriate path, and briefly summarize the decision and its main tradeoff back to the person — don't just silently write the file.