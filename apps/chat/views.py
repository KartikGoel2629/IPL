from __future__ import annotations

from django.http import HttpRequest, HttpResponse
from django.shortcuts import render
from django.views.decorators.csrf import ensure_csrf_cookie

from nl2sql.config import get_app_settings
from nl2sql.intent_router import EXAMPLE_CHIPS
from nl2sql.schema_catalog import SchemaCatalog


@ensure_csrf_cookie
def home(request: HttpRequest) -> HttpResponse:
    settings = get_app_settings()
    catalog = SchemaCatalog.from_settings(settings)
    return render(
        request,
        "chat/index.html",
        {
            "example_chips": EXAMPLE_CHIPS,
            "coverage_seasons": settings.data_seasons,
            "coverage_as_of": settings.data_as_of,
            "schema_ready": catalog.is_loaded,
            "max_question_chars": settings.max_question_chars,
        },
    )
