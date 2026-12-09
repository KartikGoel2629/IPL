"""Length and obvious-abuse checks. Run before routing. Never executes SQL."""

from __future__ import annotations

import re

from nl2sql.contracts import GuardResult

_CONTROL_CHARS = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f]")
_OVER_LENGTH_REASON = "Question is too long. Keep it under {max_chars} characters."
_EMPTY_REASON = "Ask a question about IPL records."
_ABUSE_REASON = "That input looks abusive or malformed, so it was blocked."


def check_input(question: str, *, max_chars: int) -> GuardResult:
    stripped = question.strip()
    if not stripped:
        return GuardResult(allowed=False, reason=_EMPTY_REASON)
    if len(stripped) > max_chars:
        return GuardResult(
            allowed=False,
            reason=_OVER_LENGTH_REASON.format(max_chars=max_chars),
        )
    if _CONTROL_CHARS.search(stripped):
        return GuardResult(allowed=False, reason=_ABUSE_REASON)
    return GuardResult(allowed=True)
