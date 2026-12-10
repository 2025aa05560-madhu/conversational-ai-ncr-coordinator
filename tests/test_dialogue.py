"""Extra dialogue-manager tests beyond the D4 scenarios (Member 3 – Dialogue)."""

import pytest

from src.dialogue import DialogueManager


@pytest.fixture
def dm(seeded_repo):
    return DialogueManager(seeded_repo)


def test_full_lifecycle_to_closure(dm, seeded_repo):
    steps = [
        ("ravi.se", "raise an NCR for missing fire stop sealant", "CLARIFY"),
        ("ravi.se", "shaft at level 4, block B, high", "SUCCESS"),
        ("ravi.se", "add corrective action: apply rated sealant", "SUCCESS"),
        ("ravi.se", "mark it done", "SUCCESS"),
        ("ravi.se", "close it", "BLOCKED"),
        ("ravi.se", "attach photo shaft_after.jpg", "SUCCESS"),
        ("ravi.se", "close it", "PENDING"),
        ("meera.qc", "close NCR-009", "SUCCESS"),
    ]
    for user, text, expected in steps:
        assert dm.handle(text, user=user).status == expected, text
    ncr = seeded_repo.get_ncr("NCR-009")
    assert ncr["status"] == "CLOSED" and ncr["closed_by"] == "meera.qc"
    assert seeded_repo.latest_signoff("NCR-009")["decision"] == "APPROVED"


def test_every_backend_action_is_labelled(dm):
    resp = dm.handle("close NCR-004", user="ravi.se")
    assert ("Notify inspectors", "SIMULATED") in resp.actions
    assert all(s in {"SUCCESS", "BLOCKED", "PENDING", "FAILED", "SIMULATED"} for _, s in resp.actions)


def test_only_inspector_can_approve(dm, seeded_repo):
    resp = dm.handle("approve NCR-004", user="ravi.se")
    assert resp.status == "BLOCKED"
    assert seeded_repo.latest_signoff("NCR-004") is None


def test_cannot_approve_incomplete_work(dm):
    assert dm.handle("approve NCR-002", user="meera.qc").status == "BLOCKED"


def test_rejection_then_explicit_approval(dm, seeded_repo):
    assert dm.handle("close NCR-005", user="meera.qc").status == "BLOCKED"  # rejected earlier
    assert dm.handle("approve NCR-005", user="meera.qc").status == "SUCCESS"
    assert dm.handle("close NCR-005", user="meera.qc").status == "SUCCESS"


def test_bare_id_answers_open_question(dm, seeded_repo):
    assert dm.handle("add corrective action", user="ravi.se").status == "CLARIFY"
    assert dm.handle("NCR-001", user="ravi.se").status == "CLARIFY"   # now asks for the text
    resp = dm.handle("replace honeycombed concrete", user="ravi.se")
    assert resp.status == "SUCCESS"
    assert seeded_repo.list_corrective_actions("NCR-001")[-1]["description"] == \
        "replace honeycombed concrete"


def test_clarification_gives_up_after_two_tries(dm):
    dm.handle("I want to raise an NCR", user="ravi.se")
    dm.handle("hmm", user="ravi.se")
    resp = dm.handle("err", user="ravi.se")
    assert resp.status == "CLARIFY" and "dropped" in resp.text
    assert dm.state.pending is None


def test_cancel_clears_pending(dm):
    dm.handle("I want to raise an NCR", user="ravi.se")
    assert dm.handle("cancel", user="ravi.se").text == "OK, cancelled."
    assert dm.state.pending is None


def test_no_actions_on_closed_ncr(dm):
    assert dm.handle("add corrective action for NCR-006: redo", user="ravi.se").status == "BLOCKED"
    assert dm.handle("attach photo x.jpg to NCR-006", user="ravi.se").status == "BLOCKED"


def test_unknown_user_fails_cleanly(dm):
    resp = dm.handle("show NCR-001", user="ghost")
    assert resp.status == "FAILED"


def test_mark_done_without_any_action_is_blocked(dm):
    assert dm.handle("show NCR-007", user="ravi.se").status == "INFO"
    assert dm.handle("mark it done", user="ravi.se").status == "BLOCKED"


def test_turns_are_recorded_for_transcripts(dm):
    dm.handle("show NCR-001", user="ravi.se")
    turn = dm.state.turns[-1]
    assert turn["input"] == "show NCR-001" and turn["status"] == "INFO" and turn["intent"] == "show_ncr"
