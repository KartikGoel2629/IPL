"""Thin Sarvam Chat Completions client. Numbers never come from this module."""

from __future__ import annotations

import logging
import re
from dataclasses import dataclass
from typing import Any

import httpx

from nl2sql.config import AppSettings

logger = logging.getLogger(__name__)


class SarvamError(RuntimeError):
    pass


@dataclass(frozen=True, slots=True)
class LlmCompletion:
    text: str
    prompt_tokens: int = 0
    completion_tokens: int = 0


class SarvamClient:
    def __init__(self, settings: AppSettings) -> None:
        self._settings = settings

    def complete(
        self,
        *,
        messages: list[dict[str, str]],
        temperature: float = 0.0,
        max_tokens: int = 800,
    ) -> LlmCompletion:
        if not self._settings.is_sarvam_configured:
            raise SarvamError("SARVAM_API_KEY is not set.")

        url = f"{self._settings.sarvam_base_url.rstrip('/')}/chat/completions"
        payload: dict[str, Any] = {
            "model": self._settings.sarvam_model,
            "messages": messages,
            "temperature": temperature,
            "max_tokens": max_tokens,
            # null disables think mode on sarvam-105b (otherwise content can be empty).
            "reasoning_effort": self._settings.sarvam_reasoning_effort,
        }
        headers = {
            "api-subscription-key": self._settings.sarvam_api_key,
            "Authorization": f"Bearer {self._settings.sarvam_api_key}",
            "Content-Type": "application/json",
        }
        try:
            response = httpx.post(
                url,
                json=payload,
                headers=headers,
                timeout=self._settings.sarvam_timeout_seconds,
            )
            response.raise_for_status()
        except httpx.HTTPError as error:
            logger.warning("Sarvam request failed")
            raise SarvamError("Sarvam request failed.") from error

        body = response.json()
        try:
            message = body["choices"][0]["message"]
        except (KeyError, IndexError, TypeError) as error:
            raise SarvamError("Sarvam returned an unexpected payload.") from error
        content = _message_text(message)
        if not content:
            choice = body.get("choices", [{}])[0]
            finish = choice.get("finish_reason", "unknown")
            logger.warning(
                "sarvam_empty_content",
                extra={"finish_reason": finish, "model": self._settings.sarvam_model},
            )
            hint = (
                " Think mode may have used the token budget; set SARVAM_REASONING_EFFORT=low "
                "or increase SARVAM_MAX_TOKENS_SQL."
            )
            if finish == "length":
                hint = (
                    " Response hit max_tokens while thinking. Reasoning is off by default for "
                    "SQL; raise SARVAM_MAX_TOKENS_SQL or narrow the question."
                )
            raise SarvamError(f"Sarvam returned empty content.{hint}")
        usage = body.get("usage") if isinstance(body.get("usage"), dict) else {}
        return LlmCompletion(
            text=content,
            prompt_tokens=_usage_int(usage, "prompt_tokens"),
            completion_tokens=_usage_int(usage, "completion_tokens"),
        )


def _usage_int(usage: dict[str, Any], key: str) -> int:
    value = usage.get(key, 0)
    try:
        return max(int(value), 0)
    except (TypeError, ValueError):
        return 0


def _message_text(message: dict[str, Any]) -> str:
    content = message.get("content")
    if isinstance(content, str) and content.strip():
        return content.strip()
    reasoning = message.get("reasoning_content")
    if isinstance(reasoning, str) and reasoning.strip():
        fenced = re.search(r"```(?:sql)?\s*(.*?)```", reasoning, re.IGNORECASE | re.DOTALL)
        if fenced:
            return fenced.group(1).strip()
        match = re.search(
            r"\b(SELECT\b[\s\S]*?)(?:;|\n\n|$)",
            reasoning,
            re.IGNORECASE,
        )
        if match:
            return match.group(1).strip().rstrip(";")
    return ""
