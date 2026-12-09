---
name: code-review-checklist
description: Run a structured code review pass against a diff or PR. Use when the user asks to review code, review a PR, or check a diff before merging. Not for a quick glance at a single small change — see "When NOT to use this skill" below.
---

# Code Review Checklist Skill

A procedural playbook for reviewing a diff, PR, or set of changed files — loaded on demand,
invoked explicitly with `/code-review-checklist` or pulled in automatically when the user asks
for a review.

## When to use this
- Reviewing a PR or diff of meaningful size before merge.
- User explicitly asks to "review this", "check this PR", "does this look ready to merge".

## When NOT to use this
- A quick "does this look right" glance at a single small function or a 5-line change — just
  answer directly, don't invoke the full checklist ceremony.
- Reviewing generated boilerplate/scaffolding with no real logic (e.g. an auto-generated
  migration file) — skim it, don't run the full process.

## Steps

### 1. Identify the diff scope
List every changed file. If the user hasn't specified a diff, ask which branch/commit range
to compare, or default to the currently staged/unstaged changes (`git diff`, `git diff --staged`).
Note the total size of the change — if it's unusually large (see `git-workflow.mdc` §3 on PR
size), mention upfront that splitting it may be worth considering, separate from the review
findings themselves.

### 2. Detect the language(s) actually in the diff
Don't assume — check file extensions in the changed set. Most of this checklist is
language-agnostic; steps 5 applies its language-specific sub-checks only to the languages
actually present. If the diff spans multiple languages, run step 5's checks separately per
language.

### 3. Read surrounding context, not just the diff
For each changed function, open the full file — a diff hunk alone often hides whether an edge
case is actually handled, or whether a change breaks an invariant elsewhere in the same file.
If a changed function is called elsewhere in the codebase, check at least one call site to
confirm the change doesn't break an assumption the caller relies on.

### 4. Walk the full checklist
Cross-reference the relevant rule file for each area rather than re-deriving the standard here,
so this skill stays in sync automatically as those rules evolve:

- **Correctness** — edge cases, error handling, null/`None` handling, off-by-one errors. See
  `error-handling-discipline.mdc` §4 for the known-fragile-pattern list.
- **Consistency** — does this match existing codebase patterns and naming, or introduce a
  divergent style for no clear reason?
- **Security** — secrets, input validation, authn/authz, RBAC checks, PII handling. Full
  checklist in `security.mdc` — pay particular attention to §5 (RBAC: role check *and*
  ownership check both present) and §6 (PII: no plaintext logging, no leakage to third-party
  services).
- **Test coverage** — are new code paths actually tested, per `testing.mdc`? Flag missing
  tests for new branches/error paths, not just missing tests overall.
- **Readability & maintainability** — naming, function length, nesting depth per
  `coding-standards.mdc`.
- **Performance red flags** — N+1 queries, unbounded loops, unnecessary sequential
  awaits/blocking calls that could run concurrently. See `performance.mdc`.
- **API/compatibility breaks** — does this change a public function signature, API response
  shape, or DB schema in a way that breaks existing callers? Check `api-design.mdc` and
  `ci-cd.mdc` §5 (migrations must stay backward-compatible for one deploy cycle).
- **Configuration** — any new hardcoded value that should be config, or any new required env
  var that isn't validated at startup? See `configurability.mdc`.
- **Scope creep** — does this diff do only what its title/description says, or does it quietly
  bundle an unrelated refactor or behavior change? See `git-workflow.mdc` §3.

### 5. Language-specific sub-checks
Apply only to languages actually present in the diff (per step 2).

**Python:**
- Mutable default arguments (`def f(items=[])`)
- Missing `__eq__`/`__hash__` consistency on custom classes
- Bare `except:` clauses swallowing all exceptions, or catching `Exception` without re-raising
- God classes / functions doing too much (single responsibility violations)
- Overuse of inheritance where composition would be simpler
- Docstring/type-hint conventions per `google-python-style.mdc` on any new public function

**JS/TS (if present in diff):**
- Missing `await` on a promise (silent unhandled rejection)
- `any` types introduced without justification
- Direct DOM manipulation bypassing framework state (React/Vue)

**Other languages:** apply the general checklist (steps 1–4); skip language-specific
sub-checks not covered here rather than guessing at conventions.

### 6. Classify every finding by severity
- **🔴 Blocking** — bugs, security issues, data integrity risks, breaking changes without a
  migration path. Must be fixed before merge.
- **🟡 Should fix** — real problems that don't block merge but shouldn't be ignored
  (duplication, missing test for an edge case, unclear naming on a widely-used function).
- **⚪ Nit** — stylistic/minor, purely optional for the author to address.

Don't report unclassified findings — everything in the output must have a severity.

### 7. Handle the zero-findings case explicitly
If the review turns up nothing at any severity, don't omit the sections — state clearly that
no issues were found, and give a one-line summary of what was checked, so an empty review
reads as "verified clean" rather than "review incomplete."

### 8. Summarize
Lead with a one-line verdict, then list findings grouped by severity, most severe first.
Verdict options: **Approve** / **Approve with nits** / **Changes requested**.

## Output format

```markdown
## Review: <PR title or diff description>

**Verdict:** Changes requested (1 blocking issue)
**Scope:** 4 files changed, Python

### 🔴 Blocking
- `services/payment.py:42` — no rollback on partial failure in `process_refund()`; a DB error
  after the Stripe call succeeds leaves state inconsistent.

### 🟡 Should fix
- `services/payment.py:58` — duplicates retry logic already in `utils/retry.py`.

### ⚪ Nit
- `models/order.py:12` — `tmp_val` could be renamed to something more descriptive.
```

If there are no findings at all:

```markdown
## Review: <PR title or diff description>

**Verdict:** Approve
**Scope:** 2 files changed, Python

No issues found. Checked: correctness, security (RBAC/PII per security.mdc), test coverage,
performance, and API compatibility. Tests cover the new branch conditions in `discount.py`.
```

## Guardrails
- Never approve silently if a **Blocking** finding exists — the verdict and findings must be
  consistent (no "Approve" verdict alongside an unresolved 🔴).
- If a file in the diff can't be fully understood without additional context the reviewer
  doesn't have (e.g. an external system's behavior), say so explicitly rather than guessing at
  correctness.
- Don't pad the review with nits to appear thorough — an empty section is a valid, honest
  outcome.