"""Load SYNTHETIC demo data (no real people, sites or projects).

Owner: Member 4 (Data & Testing)

Run from the repo root:
    python -m data.seed              # creates data/ncr.db
    python -m data.seed --reset      # deletes and recreates it

The NCRs are spread across every status so each use case can be demoed:
    NCR-001  OPEN              nothing done yet
    NCR-002  ACTION_PROPOSED   action proposed, not done
    NCR-003  ACTION_COMPLETED  action done, NO evidence   -> closure must be BLOCKED
    NCR-004  ACTION_COMPLETED  action + evidence, no sign-off -> PENDING approval
    NCR-005  PENDING_APPROVAL  ready, inspector REJECTED once
    NCR-006  CLOSED            fully closed (action + evidence + approval)
    NCR-007  OPEN              Block B, 10 days old (for "older than 7 days")
    NCR-008  OPEN              Block B, 2 days old  (should NOT appear in that query)
"""

from __future__ import annotations

import argparse
import os
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.db.repository import DEFAULT_DB_PATH, NCRRepository  # noqa: E402

USERS = [
    ("ravi.se", "Ravi Kumar (Site Engineer)", "site_engineer"),
    ("anita.se", "Anita Rao (Site Engineer)", "site_engineer"),
    ("meera.qc", "Meera Iyer (QA/QC Inspector)", "inspector"),
    ("john.qc", "John Mathew (QA/QC Inspector)", "inspector"),
    ("suresh.pm", "Suresh Patil (Project Manager)", "project_manager"),
]


class _Clock:
    """Mutable clock so seed records get realistic back-dated timestamps."""

    def __init__(self, now: datetime):
        self.now = now

    def __call__(self) -> datetime:
        return self.now


def seed(repo: NCRRepository, now: datetime | None = None) -> None:
    now = now or datetime.now(timezone.utc)
    real_clock = repo.clock
    clock = _Clock(now)
    repo.clock = clock

    def at(days_ago: float):
        clock.now = now - timedelta(days=days_ago)

    try:
        for username, name, role in USERS:
            repo.add_user(username, name, role)

        # NCR-001 OPEN
        at(3)
        repo.create_ncr("Honeycombing on column face", "ravi.se", block="A",
                        location="Level 2, Column C4", severity="high",
                        spec_reference="IS 456:2000 Cl. 14",
                        description="Voids visible after shuttering removal.")

        # NCR-002 ACTION_PROPOSED
        at(6)
        repo.create_ncr("Insufficient rebar cover in slab", "anita.se", block="A",
                        location="Level 3, Slab S2", severity="critical",
                        spec_reference="IS 456:2000 Cl. 26.4")
        at(5)
        repo.add_corrective_action("NCR-002", "Add cover blocks and re-check before pour", "anita.se")
        repo.update_status("NCR-002", "ACTION_PROPOSED", "anita.se")

        # NCR-003 ACTION_COMPLETED, no evidence
        at(9)
        repo.create_ncr("Misaligned door frame", "ravi.se", block="C",
                        location="Ground floor, Unit 3", severity="low")
        at(8)
        a = repo.add_corrective_action("NCR-003", "Re-fix frame to plumb", "ravi.se")
        at(7)
        repo.complete_corrective_action(a["action_id"], "ravi.se")
        repo.update_status("NCR-003", "ACTION_COMPLETED", "ravi.se")

        # NCR-004 ACTION_COMPLETED + evidence, no sign-off
        at(12)
        repo.create_ncr("Waterproofing membrane lap too short", "anita.se", block="C",
                        location="Terrace", severity="medium")
        at(11)
        a = repo.add_corrective_action("NCR-004", "Re-lay membrane with 100 mm lap", "anita.se")
        at(10)
        repo.complete_corrective_action(a["action_id"], "anita.se")
        repo.add_evidence("NCR-004", "photo", "ncr004_terrace_after.jpg", "anita.se",
                          "Photo of relaid membrane")
        repo.update_status("NCR-004", "ACTION_COMPLETED", "anita.se")

        # NCR-005 PENDING_APPROVAL, rejected once
        at(15)
        repo.create_ncr("Cube test below target strength", "ravi.se", block="B",
                        location="Level 1, Beam B7", severity="critical",
                        spec_reference="IS 456:2000 Cl. 16")
        at(14)
        a = repo.add_corrective_action("NCR-005", "Core test and structural review", "ravi.se")
        at(12)
        repo.complete_corrective_action(a["action_id"], "ravi.se")
        repo.add_evidence("NCR-005", "test_report", "core_test_B7.pdf", "ravi.se")
        repo.update_status("NCR-005", "PENDING_APPROVAL", "ravi.se")
        at(11)
        repo.record_signoff("NCR-005", "meera.qc", "REJECTED", "Need structural consultant's note")

        # NCR-006 CLOSED
        at(20)
        repo.create_ncr("Wrong grade of tiles laid", "anita.se", block="A",
                        location="Lobby", severity="low")
        at(19)
        a = repo.add_corrective_action("NCR-006", "Replace with approved tiles", "anita.se")
        at(17)
        repo.complete_corrective_action(a["action_id"], "anita.se")
        repo.add_evidence("NCR-006", "photo", "lobby_tiles_replaced.jpg", "anita.se")
        at(16)
        repo.record_signoff("NCR-006", "john.qc", "APPROVED", "Verified on site")
        repo.update_status("NCR-006", "CLOSED", "john.qc")

        # NCR-007 OPEN, Block B, 10 days old
        at(10)
        repo.create_ncr("Cracks in plaster", "ravi.se", block="B",
                        location="Level 2, Corridor", severity="medium")

        # NCR-008 OPEN, Block B, 2 days old
        at(2)
        repo.create_ncr("Missing fire-stop sealant", "anita.se", block="B",
                        location="Level 3, Shaft", severity="high")
    finally:
        repo.clock = real_clock


def main() -> None:
    parser = argparse.ArgumentParser(description="Load synthetic NCR demo data.")
    parser.add_argument("--db", default=DEFAULT_DB_PATH, help="SQLite file (default: %(default)s)")
    parser.add_argument("--reset", action="store_true", help="Delete the database first")
    args = parser.parse_args()

    if args.reset and os.path.exists(args.db):
        os.remove(args.db)

    with NCRRepository(args.db) as repo:
        repo.init_schema()
        if repo.list_users():
            print(f"{args.db} already has data. Use --reset to recreate it.")
            return
        seed(repo)
        print(f"Seeded {len(repo.list_users())} users and {len(repo.list_ncrs())} NCRs into {args.db}")
        for n in sorted(repo.list_ncrs(), key=lambda r: r["ncr_id"]):
            print(f"  {n['ncr_id']}  {n['status']:<17} {n['block'] or '-':<8} {n['title']}")


if __name__ == "__main__":
    main()
