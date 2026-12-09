from __future__ import annotations

from django.contrib import admin

from apps.api.models import QueryFeedback, QueryLog


@admin.register(QueryLog)
class QueryLogAdmin(admin.ModelAdmin):
    list_display = ("request_id", "outcome", "status", "route", "latency_ms", "created_at")
    search_fields = ("request_id", "status", "route", "outcome", "l2")
    readonly_fields = (
        "request_id",
        "question",
        "status",
        "route",
        "domain",
        "error_code",
        "latency_ms",
        "outcome",
        "l2",
        "sql_source",
        "repair_attempt",
        "prompt_tokens",
        "completion_tokens",
        "confidence",
        "tables",
        "created_at",
    )


@admin.register(QueryFeedback)
class QueryFeedbackAdmin(admin.ModelAdmin):
    list_display = ("request_id", "rating", "created_at")
