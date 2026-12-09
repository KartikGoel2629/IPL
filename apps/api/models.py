from __future__ import annotations

from django.db import models


class QueryLog(models.Model):
    request_id = models.CharField(max_length=64, unique=True)
    question = models.CharField(max_length=300)
    status = models.CharField(max_length=16)
    route = models.CharField(max_length=32, blank=True)
    domain = models.CharField(max_length=32, blank=True)
    error_code = models.CharField(max_length=32, blank=True)
    latency_ms = models.PositiveIntegerField(default=0)
    outcome = models.CharField(max_length=16, blank=True, default="")
    l2 = models.CharField(max_length=64, blank=True, default="")
    sql_source = models.CharField(max_length=16, blank=True, default="")
    repair_attempt = models.PositiveSmallIntegerField(default=0)
    prompt_tokens = models.PositiveIntegerField(default=0)
    completion_tokens = models.PositiveIntegerField(default=0)
    confidence = models.FloatField(null=True, blank=True)
    tables = models.CharField(max_length=300, blank=True, default="")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]


class QueryFeedback(models.Model):
    request_id = models.CharField(max_length=64, db_index=True)
    rating = models.CharField(max_length=8)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["request_id"], name="unique_feedback_per_request"),
        ]
