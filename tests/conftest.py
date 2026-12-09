from __future__ import annotations

import os

# Before DeepEval is imported. The library phones home unless this is set.
os.environ.setdefault("DEEPEVAL_TELEMETRY_OPT_OUT", "YES")

import pytest


@pytest.fixture
def api_client():
    from django.test import Client

    return Client(enforce_csrf_checks=True)
