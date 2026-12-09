from __future__ import annotations

from django.urls import path

from apps.chat import views

urlpatterns = [
    path("", views.home, name="home"),
]
