"""End-to-end conversation tests for D4 (owner: Member 4).

These drive the full chatbot. They are SKIPPED automatically until Member 3's
``src/dialogue/manager.py`` exists, then they run without any change.

Agreed interface (see docs/INTERFACE.md):

    from src.dialogue.manager import DialogueManager
    dm = DialogueManager(repo)                  # one instance = one chat session
    resp = dm.handle("close NCR-003", user="ravi.se")
    resp.status  -> "SUCCESS" | "BLOCKED" | "PENDING" | "FAILED" | "SIMULATED" | "CLARIFY" | "INFO"
    resp.text    -> message shown to the user

Each test ID (TS-x / NEG-x) matches a row in the D4 test table.
"""

from __future__ import annotations

import pytest

manager = pytest.importorskip(
    "src.dialogue.manager", reason="Dialogue manager (Member 3) not integrated yet"
)


@pytest.fixture
def dm(seeded_repo):
    return manager.DialogueManager(seeded_repo)


# ------------------------------------------------------- scenario tests --
def test_TS1_raise_ncr_asks_for_missing_details(dm, seeded_repo):
    """UC1: vague request -> bot asks a clarifying question, does not invent data."""
    before = len(seeded_repo.list_ncrs())
    resp = dm.handle("I want to raise an NCR", user="ravi.se")
    assert resp.status == "CLARIFY"
    assert len(seeded_repo.list_ncrs()) == before  # nothing created yet

    resp = dm.handle("Honeycombing on column C4, level 2, Block A, high severity", user="ravi.se")
    assert resp.status == "SUCCESS"
    assert len(seeded_repo.list_ncrs()) == before + 1


def test_TS2_multi_turn_context_is_retained(dm, seeded_repo):
    """UC2 (multi-turn): 'it' refers to the NCR from the previous turn; no ID re-asked."""
    dm.handle("show NCR-001", user="ravi.se")
    resp = dm.handle("add corrective action: chip loose concrete and re-grout", user="ravi.se")
    assert resp.status == "SUCCESS"
    assert "which ncr" not in resp.text.lower()
    actions = seeded_repo.list_corrective_actions("NCR-001")
    assert actions and "re-grout" in actions[-1]["description"]

    resp = dm.handle("mark it done", user="ravi.se")
    assert resp.status == "SUCCESS"
    assert seeded_repo.list_corrective_actions("NCR-001")[-1]["completed"] == 1


def test_TS3_closure_blocked_without_evidence(dm, seeded_repo):
    """UC3: closing NCR-003 must be BLOCKED and list what is missing."""
    resp = dm.handle("close NCR-003", user="meera.qc")
    assert resp.status == "BLOCKED"
    assert "evidence" in resp.text.lower()
    assert seeded_repo.get_ncr("NCR-003")["status"] != "CLOSED"


def test_TS4_non_inspector_close_goes_to_pending(dm, seeded_repo):
    """UC4: site engineer asks to close a ready NCR -> PENDING approval, not CLOSED."""
    resp = dm.handle("close NCR-004", user="ravi.se")
    assert resp.status == "PENDING"
    assert seeded_repo.get_ncr("NCR-004")["status"] != "CLOSED"


def test_TS5_query_open_ncrs_in_block_older_than_7_days(dm):
    """UC5: filtered retrieval from the database."""
    resp = dm.handle("show open NCRs in Block B older than 7 days", user="suresh.pm")
    assert resp.status in {"SUCCESS", "INFO"}
    assert "NCR-007" in resp.text
    assert "NCR-008" not in resp.text


# ------------------------------------------------------ negative / edge --
def test_NEG1_unknown_ncr_fails_gracefully(dm):
    """Invalid input: NCR does not exist -> FAILED message, no crash, no fake success."""
    resp = dm.handle("close NCR-999", user="meera.qc")
    assert resp.status == "FAILED"
    assert "999" in resp.text


def test_NEG2_database_unavailable_reports_failure(dm, seeded_repo):
    """Failed operation: DB connection lost -> FAILED, never 'closed successfully'."""
    seeded_repo.close()
    resp = dm.handle("close NCR-004", user="meera.qc")
    assert resp.status == "FAILED"
    assert "success" not in resp.text.lower()


def test_NEG3_empty_or_gibberish_input(dm):
    """Edge input: empty / nonsense text -> clarification, not a crash."""
    for text in ["", "   ", "asdfgh qwerty"]:
        resp = dm.handle(text, user="ravi.se")
        assert resp.status in {"CLARIFY", "FAILED", "INFO"}
