"""Checks that the synthetic demo data supports every use case (owner: Member 4)."""

EXPECTED_STATUS = {
    "NCR-001": "OPEN",
    "NCR-002": "ACTION_PROPOSED",
    "NCR-003": "ACTION_COMPLETED",
    "NCR-004": "ACTION_COMPLETED",
    "NCR-005": "PENDING_APPROVAL",
    "NCR-006": "CLOSED",
    "NCR-007": "OPEN",
    "NCR-008": "OPEN",
}


def test_seed_creates_users_and_ncrs(seeded_repo):
    assert len(seeded_repo.list_users()) == 5
    assert {n["ncr_id"]: n["status"] for n in seeded_repo.list_ncrs()} == EXPECTED_STATUS


def test_seed_has_a_blockable_ncr(seeded_repo):
    # Use case 3: closure must be blocked because evidence is missing
    assert "evidence" in seeded_repo.get_closure_facts("NCR-003")["missing"]


def test_seed_has_an_ncr_waiting_only_for_signoff(seeded_repo):
    # Use case 4: everything done except inspector sign-off
    assert seeded_repo.get_closure_facts("NCR-004")["missing"] == ["inspector_signoff"]


def test_seed_closed_ncr_is_consistent(seeded_repo):
    facts = seeded_repo.get_closure_facts("NCR-006")
    assert facts["missing"] == []
    assert seeded_repo.get_ncr("NCR-006")["closed_by"] == "john.qc"


def test_seed_uses_only_synthetic_users(seeded_repo):
    # Brief: no real personal data. All demo users use the .se/.qc/.pm convention.
    assert all(u["username"].split(".")[-1] in {"se", "qc", "pm"}
               for u in seeded_repo.list_users())
