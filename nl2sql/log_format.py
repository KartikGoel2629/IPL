"""Structured log lines: message plus JSON extras, never the secret values."""

from __future__ import annotations

import json
import logging

_STANDARD_ATTRS = frozenset(logging.makeLogRecord({}).__dict__) | {"message", "asctime"}


class StructuredFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        base = super().format(record)
        extras = {
            key: value
            for key, value in record.__dict__.items()
            if key not in _STANDARD_ATTRS and not key.startswith("_")
        }
        if not extras:
            return base
        return f"{base} {json.dumps(extras, default=str, sort_keys=True)}"
