"""Typed environment config. Loaded once; secrets never have defaults."""

from __future__ import annotations

from functools import lru_cache

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class AppSettings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    django_secret_key: str = Field(
        default="dev-only-change-me-not-for-production",
        description="Django SECRET_KEY. Override in every non-local environment.",
    )
    django_debug: bool = False
    django_allowed_hosts: str = "127.0.0.1,localhost"

    sarvam_api_key: str = ""
    sarvam_model: str = "sarvam-105b"
    sarvam_base_url: str = "https://api.sarvam.ai/v1"
    sarvam_timeout_seconds: float = 30.0
    sarvam_max_tokens_sql: int = 1024
    sarvam_reasoning_effort: str | None = Field(
        default=None,
        description="Set low/medium/high for think mode, or leave unset to disable (best for SQL).",
    )

    sql_use_templates: bool = Field(
        default=False,
        description="When false, Sarvam generates SQL whenever the API key is set.",
    )
    sql_max_repair_attempts: int = Field(
        default=1,
        ge=0,
        le=2,
        description="Extra SQL generation attempts after a validation or execution error. 0 disables repair.",
    )

    analytics_database_url: str = ""
    query_timeout_seconds: int = 5
    max_result_rows: int = 100
    max_question_chars: int = 300

    data_seasons: str = "TBD"
    data_as_of: str = "schema pending"

    rate_limit_per_minute: int = 20

    mlflow_tracking_uri: str = "sqlite:///mlflow.db"
    mlflow_experiment: str = "ipl-nl2sql"
    mlflow_trace_live_queries: bool = True

    @field_validator("django_debug", "sql_use_templates", "mlflow_trace_live_queries", mode="before")
    @classmethod
    def parse_bool_flag(cls, value: object) -> object:
        if isinstance(value, str):
            return value.strip().lower() in {"1", "true", "yes", "on"}
        return value

    @field_validator("sarvam_reasoning_effort", mode="before")
    @classmethod
    def parse_reasoning_effort(cls, value: object) -> object:
        if value is None:
            return None
        if isinstance(value, str) and not value.strip():
            return None
        return value

    @property
    def allowed_hosts_list(self) -> list[str]:
        return [host.strip() for host in self.django_allowed_hosts.split(",") if host.strip()]

    @property
    def is_sarvam_configured(self) -> bool:
        return bool(self.sarvam_api_key.strip())

    @property
    def is_analytics_configured(self) -> bool:
        from nl2sql.schema_catalog import resolve_analytics_database_url

        return bool(resolve_analytics_database_url(self).strip())


@lru_cache
def get_app_settings() -> AppSettings:
    return AppSettings()
