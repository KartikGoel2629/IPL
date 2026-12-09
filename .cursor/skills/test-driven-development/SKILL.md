---
name: test-driven-development
description: Use when implementing new functionality where behavior can be clearly specified upfront, or when the user explicitly asks to "do this test-first" / "TDD this" / "write the test first". Enforces the red-green-refactor sequence — writing a failing test before implementation — rather than writing tests after the fact. Complements testing.mdc, which governs test naming/structure conventions.
---

# Test-Driven Development

Write the test first, watch it fail for the right reason, implement the minimum to pass, then refactor — in that order, not tests-as-an-afterthought.

## When to use this
- New function/feature with behavior that can be specified concretely before writing implementation code.
- User explicitly requests TDD, or the task is bug-fixing (write a test that reproduces the bug first, then fix it).

## When NOT to use this
- Exploratory/spike code where the shape of the solution isn't known yet — write the test after you've explored, not before, or you'll be testing throwaway code.
- Trivial one-line changes where a full red-green-refactor cycle adds ceremony without value.
- UI/visual work where the "test" is really a visual check, not a behavioral assertion.

## Process

### Step 1 — Red: write a failing test
- Write the smallest test that captures one specific piece of desired behavior — not the whole feature at once.
- Name it per `google-python-style.mdc`'s convention: `test_<method_under_test>_<state>`.
- **Run the test and confirm it fails** — and fails for the *expected* reason (missing function/wrong behavior), not for an unrelated error (import error, typo). A test that "fails" due to a syntax error hasn't proven anything yet.

```python
def test_calculate_discount_returns_zero_for_non_premium_user():
    user = build_user(is_premium=False)
    assert calculate_discount(user) == 0
```

### Step 2 — Green: write the minimum code to pass
- Implement just enough to make the test pass — resist the urge to build out the full feature in one step.
- Run the test again and confirm it now passes.
- Don't move to the next behavior until this one is green.

### Step 3 — Refactor
- With a passing test as a safety net, clean up the implementation: remove duplication, improve naming, extract functions — per `coding-standards.mdc`.
- Re-run the test after refactoring to confirm behavior didn't change.

### Step 4 — Repeat
- Pick the next specific behavior (edge case, error condition, boundary value) and go back to Step 1.
- Build up coverage incrementally — one behavior, one red-green-refactor cycle at a time — rather than writing ten tests upfront and then implementing everything at once.

## Guardrails
- Never write the implementation first "just this once" and backfill the test — if that happens, say so explicitly rather than presenting backfilled tests as if they were written test-first.
- If a test can't be made to fail for the right reason (e.g. it passes even with no implementation), the test itself is broken — fix the test before writing any implementation.
- Keep each cycle small. If a single test requires touching five files to go green, the behavior being tested is probably too large — break it down further.

## Output
After each complete cycle, briefly state what behavior was covered and confirm both that the test failed first (red) and now passes (green) — don't just show the final code.