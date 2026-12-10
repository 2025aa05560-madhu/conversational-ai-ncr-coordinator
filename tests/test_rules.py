"""Unit tests for the closure business rules (Member 3 – Rules)."""

import pytest

from src.rules.closure import can_transition, describe_missing, evaluate_closure


def facts(status="ACTION_COMPLETED", missing=(), signoff=None):
    return {"ncr_id": "NCR-010", "status": status, "missing": list(missing),
            "latest_signoff": signoff}


def test_already_closed():
    assert evaluate_closure(facts("CLOSED"), "inspector").outcome == "ALREADY_CLOSED"


@pytest.mark.parametrize("missing", [
    ["corrective_action", "evidence", "inspector_signoff"],
    ["corrective_action_completed", "inspector_signoff"],
    ["evidence", "inspector_signoff"],
    ["evidence"],
])
@pytest.mark.parametrize("role", ["inspector", "site_engineer", "project_manager"])
def test_incomplete_work_is_blocked_for_everyone(missing, role):
    d = evaluate_closure(facts(missing=missing), role)
    assert d.outcome == "BLOCKED"
    assert d.missing == missing


@pytest.mark.parametrize("role", ["site_engineer", "project_manager"])
def test_non_inspector_goes_to_pending(role):
    assert evaluate_closure(facts(missing=["inspector_signoff"]), role).outcome == "PENDING"
    assert evaluate_closure(facts(missing=[]), role).outcome == "PENDING"


def test_inspector_close_without_signoff_counts_as_approval():
    assert evaluate_closure(facts(missing=["inspector_signoff"]), "inspector").outcome == \
        "APPROVE_AND_CLOSE"


def test_inspector_must_overturn_rejection_explicitly():
    rej = {"decision": "REJECTED", "signed_at": "2026-11-20T10:00:00+00:00", "remarks": "redo"}
    d = evaluate_closure(facts(missing=["inspector_signoff"], signoff=rej), "inspector")
    assert d.outcome == "BLOCKED" and "approve NCR-010" in d.reason


def test_fully_ready_inspector_closes():
    assert evaluate_closure(facts(missing=[]), "inspector").outcome == "CLOSE"


def test_transitions():
    assert can_transition("OPEN", "ACTION_PROPOSED")
    assert not can_transition("OPEN", "CLOSED")
    assert not can_transition("CLOSED", "OPEN")


def test_describe_missing_is_readable():
    assert describe_missing(["evidence"]).startswith("evidence")
