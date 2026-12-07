"""Shared pytest fixtures (owner: Member 4)."""

from __future__ import annotations

from datetime import datetime, timezone

import pytest

from data.seed import seed
from src.db.repository import NCRRepository

FIXED_NOW = datetime(2026, 12, 1, 9, 0, 0, tzinfo=timezone.utc)


@pytest.fixture
def repo():
    """Empty in-memory database with the schema and a few users."""
    r = NCRRepository(":memory:", clock=lambda: FIXED_NOW)
    r.init_schema()
    r.add_user("ravi.se", "Ravi Kumar", "site_engineer")
    r.add_user("meera.qc", "Meera Iyer", "inspector")
    r.add_user("suresh.pm", "Suresh Patil", "project_manager")
    yield r
    r.close()


@pytest.fixture
def seeded_repo():
    """In-memory database loaded with the full synthetic demo data set."""
    r = NCRRepository(":memory:", clock=lambda: FIXED_NOW)
    r.init_schema()
    seed(r, now=FIXED_NOW)
    yield r
    r.close()
