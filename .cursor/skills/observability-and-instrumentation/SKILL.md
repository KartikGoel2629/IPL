---
name: observability-and-instrumentation
description: Use when adding logging, metrics, or tracing to code, when debugging a production issue that needs better visibility, or when a new service/endpoint/job is being built and needs instrumentation before it ships. Triggers on requests like "add logging to this", "how do I monitor this", "instrument this function", "why can't I see what's happening in prod".
---

# Observability & Instrumentation

Structured visibility into what code is actually doing at runtime — logs, metrics, and traces — added deliberately, not as an afterthought once something breaks.

## When to use this
- New endpoint, background job, or service being written — instrument it before considering it done, not after the first incident.
- An existing piece of code has an active bug and there isn't enough visibility to diagnose it.
- Someone asks "how do I know if X is working in production."

## When NOT to use this
- One-off debug scripts, local exploration code, or throwaway prototypes.
- Trivial pure functions with no I/O, external calls, or failure modes worth tracking.

## Process

### 1. Identify what actually needs visibility
Ask three questions before adding anything:
- What would I need to know to debug this at 2am if it broke?
- What would tell me this is *slow*, not just broken?
- What business-relevant event does this represent (an order placed, a payment failed)?

Don't instrument everything uniformly — instrument decision points, boundaries (external API calls, DB queries), and failure paths most heavily.

### 2. Logging
- Use structured logging (key-value pairs / JSON), not string-concatenated messages — logs need to be queryable, not just readable.
- Log at the right level: `debug` for internal detail, `info` for normal significant events, `warning` for recoverable problems, `error` for failures needing attention.
- Never log secrets or PII in plaintext — log a stable ID (`user_id=482`), not the raw value (`email=jane@x.com`). This mirrors `security.mdc`'s PII section — apply that rule here.
- Every `except` block that's caught and handled should log *why* it happened, with enough context to reproduce (inputs, not just the exception message).

```python
# Bad
logger.info("done")
print(f"Error: {e}")

# Good
logger.info("order_processed", extra={"order_id": order.id, "duration_ms": elapsed_ms})
logger.error("payment_failed", extra={"order_id": order.id, "reason": str(e)}, exc_info=True)
```

### 3. Metrics
- Track the four golden signals where relevant: latency, traffic, errors, saturation.
- Prefer counters for "how many times did X happen" and histograms/timers for "how long did X take" — don't log timing data as text when a metric would be queried and graphed instead.
- Name metrics consistently: `<domain>.<action>.<outcome>` (e.g. `orders.checkout.success`, `orders.checkout.failure`).

### 4. Tracing (for anything with multiple hops — API → service → DB → external call)
- Propagate a request/trace ID through the whole call chain so a single request can be followed across logs and services.
- Wrap external calls (DB, third-party API, queue) in spans so latency can be attributed to the actual slow component, not just "the request was slow."

### 5. Alerting hooks
- Anything logged at `error` level that represents a real production problem should be something a human could plausibly want alerted on — don't bury real failures in noisy `error`-level logs used for expected, handled conditions.

## Output
When done, summarize what was instrumented and why: which log lines were added, what they capture, and any metric/trace additions — so the person can verify the *right* things are now visible, not just that something was added.