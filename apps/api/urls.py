from __future__ import annotations

from django.urls import path

from apps.api import views

urlpatterns = [
    path("query", views.query, name="api-query"),
    path("health", views.health, name="api-health"),
    path("coverage", views.coverage, name="api-coverage"),
    path("feedback", views.feedback, name="api-feedback"),
]
