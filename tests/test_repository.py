"""Unit tests for the data layer (owner: Member 4).

Run:  pytest -v tests/test_repository.py
"""

from __future__ import annotations

import sqlite3

import pytest

from src.db.repository import (
    NCRRepository,
    NotFoundError,
    RepositoryError,
    ValidationError,
    normalize_block,
    normalize_ncr_id,
)


# ----------------------------------------------------------------- helpers --
@pytest.mark.parametrize(
    "raw, expected",
    [("NCR-007", "NCR-007"), ("ncr 7", "NCR-007"), ("ncr-0012", "NCR-012"),
     ("15", "NCR-015"), (" NCR#3 ", "NCR-003")],
)
def test_normalize_ncr_id_accepts_loose_formats(raw, expected):
    assert normalize_ncr_id(raw) == expected


@pytest.mark.parametrize("raw", ["", "abc", "NCR-", "column C4", None])
def test_normalize_ncr_id_rejects_garbage(raw):
    with pytest.raises(ValidationError):
        normalize_ncr_id(raw)


@pytest.mark.parametrize(
    "raw, expected",
    [("b", "Block B"), ("Block b", "Block B"), ("BLOCK C", "Block C"),
     ("Tower 1 podium", "Tower 1 podium"), (None, None), ("  ", None)],
)
def test_normalize_block(raw, expected):
    assert normalize_block(raw) == expected


# ---------------------------------------------------------------- schema --
def test_init_schema_is_idempotent(repo):
    repo.init_schema()  # second call must not fail or wipe data
    assert len(repo.list_users()) == 3


def test_schema_creates_all_tables(repo):
    names = {r["name"] for r in repo._query("SELECT name FROM sqlite_master WHERE type='table'")}
    assert {"users", "ncr", "corrective_action", "evidence", "signoff", "audit_log"} <= names


# ----------------------------------------------------------------- users --
def test_add_user_rejects_unknown_role(repo):
    with pytest.raises(ValidationError):
        repo.add_user("x", "X", "plumber")


def test_duplicate_username_fails_cleanly(repo):
    with pytest.raises(ValidationError):
        repo.add_user("ravi.se", "Duplicate", "site_engineer")


# ------------------------------------------------------------------- NCR --
def test_create_ncr_assigns_sequential_ids_and_defaults(repo):
    first = repo.create_ncr("Honeycombing", "ravi.se", block="b", location="L2 C4")
    second = repo.create_ncr("Cracks", "ravi.se")
    assert first["ncr_id"] == "NCR-001"
    assert second["ncr_id"] == "NCR-002"
    assert first["status"] == "OPEN"
    assert first["severity"] == "medium"
    assert first["block"] == "Block B"
    assert first["raised_at"] == "2026-12-01T09:00:00+00:00"


def test_create_ncr_requires_title(repo):
    with pytest.raises(ValidationError):
        repo.create_ncr("   ", "ravi.se")


def test_create_ncr_rejects_bad_severity(repo):
    with pytest.raises(ValidationError):
        repo.create_ncr("Crack", "ravi.se", severity="extreme")


def test_create_ncr_unknown_user(repo):
    with pytest.raises(NotFoundError):
        repo.create_ncr("Crack", "ghost")


def test_get_ncr_with_loose_id(repo):
    repo.create_ncr("Crack", "ravi.se")
    assert repo.get_ncr("ncr 1")["ncr_id"] == "NCR-001"


def test_get_missing_ncr_raises_not_found(repo):
    with pytest.raises(NotFoundError):
        repo.get_ncr("NCR-999")


def test_find_ncr_returns_none_instead_of_raising(repo):
    assert repo.find_ncr("NCR-999") is None
    assert repo.find_ncr("not an id") is None


def test_update_status_and_close_sets_closed_fields(repo):
    repo.create_ncr("Crack", "ravi.se")
    closed = repo.update_status("NCR-001", "CLOSED", "meera.qc")
    assert closed["status"] == "CLOSED"
    assert closed["closed_by"] == "meera.qc"
    reopened = repo.update_status("NCR-001", "OPEN", "meera.qc")
    assert reopened["closed_by"] is None and reopened["closed_at"] is None


def test_update_status_rejects_unknown_status(repo):
    repo.create_ncr("Crack", "ravi.se")
    with pytest.raises(ValidationError):
        repo.update_status("NCR-001", "DONE", "ravi.se")


# -------------------------------------------------------------- filters --
def test_list_open_ncrs_in_block_older_than_7_days(seeded_repo):
    rows = seeded_repo.list_ncrs(block="B", older_than_days=7, open_only=True)
    ids = [r["ncr_id"] for r in rows]
    assert "NCR-007" in ids          # 10 days old, Block B, OPEN
    assert "NCR-008" not in ids      # only 2 days old
    assert "NCR-005" in ids          # Block B, pending approval, 15 days old
    assert all(r["status"] != "CLOSED" for r in rows)


def test_list_by_status_and_severity(seeded_repo):
    assert [r["ncr_id"] for r in seeded_repo.list_ncrs(status="CLOSED")] == ["NCR-006"]
    crit = {r["ncr_id"] for r in seeded_repo.list_ncrs(severity="critical")}
    assert crit == {"NCR-002", "NCR-005"}


def test_list_rejects_bad_filters(seeded_repo):
    with pytest.raises(ValidationError):
        seeded_repo.list_ncrs(status="FINISHED")
    with pytest.raises(ValidationError):
        seeded_repo.list_ncrs(older_than_days=-1)


# ---------------------------------------------------- corrective action --
def test_corrective_action_lifecycle(repo):
    repo.create_ncr("Crack", "ravi.se")
    action = repo.add_corrective_action("NCR-001", "Fill and re-plaster", "ravi.se")
    assert action["completed"] == 0
    done = repo.complete_corrective_action(action["action_id"], "ravi.se")
    assert done["completed"] == 1 and done["completed_by"] == "ravi.se"


def test_cannot_complete_action_twice(repo):
    repo.create_ncr("Crack", "ravi.se")
    a = repo.add_corrective_action("NCR-001", "Fix", "ravi.se")
    repo.complete_corrective_action(a["action_id"], "ravi.se")
    with pytest.raises(ValidationError):
        repo.complete_corrective_action(a["action_id"], "ravi.se")


def test_action_on_missing_ncr_fails(repo):
    with pytest.raises(NotFoundError):
        repo.add_corrective_action("NCR-050", "Fix", "ravi.se")


def test_empty_action_description_fails(repo):
    repo.create_ncr("Crack", "ravi.se")
    with pytest.raises(ValidationError):
        repo.add_corrective_action("NCR-001", "  ", "ravi.se")


# -------------------------------------------------------------- evidence --
def test_add_and_list_evidence(repo):
    repo.create_ncr("Crack", "ravi.se")
    repo.add_evidence("NCR-001", "Photo", "after.jpg", "ravi.se", "after repair")
    ev = repo.list_evidence("NCR-001")
    assert len(ev) == 1 and ev[0]["kind"] == "photo"


def test_evidence_rejects_unknown_kind_and_empty_reference(repo):
    repo.create_ncr("Crack", "ravi.se")
    with pytest.raises(ValidationError):
        repo.add_evidence("NCR-001", "video", "x.mp4", "ravi.se")
    with pytest.raises(ValidationError):
        repo.add_evidence("NCR-001", "photo", "", "ravi.se")


# -------------------------------------------------------------- sign-off --
def test_only_inspector_can_sign_off(repo):
    repo.create_ncr("Crack", "ravi.se")
    with pytest.raises(ValidationError):
        repo.record_signoff("NCR-001", "ravi.se", "APPROVED")
    s = repo.record_signoff("NCR-001", "meera.qc", "approved", "OK")
    assert s["decision"] == "APPROVED"


def test_latest_signoff_wins(repo):
    repo.create_ncr("Crack", "ravi.se")
    repo.record_signoff("NCR-001", "meera.qc", "REJECTED")
    repo.record_signoff("NCR-001", "meera.qc", "APPROVED")
    assert repo.latest_signoff("NCR-001")["decision"] == "APPROVED"


# ---------------------------------------------------------- closure facts --
def test_closure_facts_for_fresh_ncr_lists_everything_missing(repo):
    repo.create_ncr("Crack", "ravi.se")
    facts = repo.get_closure_facts("NCR-001")
    assert facts["missing"] == ["corrective_action", "evidence", "inspector_signoff"]


def test_closure_facts_progress_to_nothing_missing(repo):
    repo.create_ncr("Crack", "ravi.se")
    a = repo.add_corrective_action("NCR-001", "Fix", "ravi.se")
    assert "corrective_action_completed" in repo.get_closure_facts("NCR-001")["missing"]
    repo.complete_corrective_action(a["action_id"], "ravi.se")
    repo.add_evidence("NCR-001", "photo", "after.jpg", "ravi.se")
    assert repo.get_closure_facts("NCR-001")["missing"] == ["inspector_signoff"]
    repo.record_signoff("NCR-001", "meera.qc", "APPROVED")
    assert repo.get_closure_facts("NCR-001")["missing"] == []


def test_rejected_signoff_still_counts_as_missing(seeded_repo):
    facts = seeded_repo.get_closure_facts("NCR-005")
    assert facts["latest_signoff"]["decision"] == "REJECTED"
    assert facts["missing"] == ["inspector_signoff"]


# ----------------------------------------------------------------- audit --
def test_successful_write_is_audited_as_success(repo):
    repo.create_ncr("Crack", "ravi.se")
    log = repo.list_audit("NCR-001") or repo.list_audit()
    assert any(e["action"] == "CREATE_NCR" and e["outcome"] == "SUCCESS" for e in log)


def test_failed_write_is_audited_as_failed_not_success(repo):
    with pytest.raises(NotFoundError):
        repo.add_evidence("NCR-404", "photo", "x.jpg", "ravi.se")
    entry = repo.list_audit("NCR-404")[0]
    assert entry["action"] == "ADD_EVIDENCE"
    assert entry["outcome"] == "FAILED"
    assert repo._query("SELECT COUNT(*) c FROM evidence")[0]["c"] == 0  # nothing half-written


def test_other_modules_can_log_blocked_and_pending(repo):
    repo.create_ncr("Crack", "ravi.se")
    repo.log_event("CLOSE_NCR", "BLOCKED", "NCR-001", "ravi.se", "missing evidence")
    assert repo.list_audit("NCR-001")[0]["outcome"] == "BLOCKED"
    with pytest.raises(ValidationError):
        repo.log_event("CLOSE_NCR", "MAYBE")


# ------------------------------------------------------- database failure --
def test_closed_database_raises_repository_error_not_crash(repo):
    repo.close()
    with pytest.raises(RepositoryError):
        repo.list_ncrs()


def test_corrupt_database_file_raises_repository_error(tmp_path):
    bad = tmp_path / "broken.db"
    bad.write_bytes(b"this is not a sqlite database" * 100)
    r = NCRRepository(bad)
    with pytest.raises(RepositoryError):
        r.init_schema()
    r.close()


def test_file_database_persists_between_connections(tmp_path):
    path = tmp_path / "ncr.db"
    with NCRRepository(path) as r1:
        r1.init_schema()
        r1.add_user("ravi.se", "Ravi", "site_engineer")
        r1.create_ncr("Crack", "ravi.se")
    with NCRRepository(path) as r2:
        assert r2.get_ncr("NCR-001")["title"] == "Crack"


def test_foreign_keys_are_enforced(repo):
    with pytest.raises(sqlite3.IntegrityError):
        with repo.conn:
            repo.conn.execute(
                "INSERT INTO evidence (ncr_id, kind, reference, added_by, added_at) "
                "VALUES ('NCR-777', 'photo', 'x', 'ravi.se', 'now')"
            )
