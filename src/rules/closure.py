"""Closure business rules (Member 3 – Dialogue & rules).

Pure functions: they read the facts from ``NCRRepository.get_closure_facts``
and the user's role, and return a decision. They never touch the database,
so every rule can be unit-tested on plain dicts.

Rule: an NCR can be CLOSED only when
    1. at least one corrective action exists and all are completed,
    2. at least one piece of evidence is attached, and
    3. an inspector has approved it (latest sign-off = APPROVED).
Only an inspector may close. If a non-inspector asks to close an NCR whose
work is complete, it goes to PENDING_APPROVAL instead.
"""

from __future__ import annotations

from dataclasses import dataclass, field

MISSING_LABELS = {
    "corrective_action": "a corrective action",
    "corrective_action_completed": "completion of the corrective action",
    "evidence": "evidence (photo, document, test report or note)",
    "inspector_signoff": "inspector sign-off",
}

# Allowed status moves. The rule engine checks these; the database does not.
TRANSITIONS = {
    "OPEN": {"ACTION_PROPOSED"},
    "ACTION_PROPOSED": {"ACTION_COMPLETED", "OPEN"},
    "ACTION_COMPLETED": {"PENDING_APPROVAL", "CLOSED", "ACTION_PROPOSED"},
    "PENDING_APPROVAL": {"CLOSED", "ACTION_PROPOSED", "ACTION_COMPLETED"},
    "CLOSED": set(),
}


@dataclass
class ClosureDecision:
    outcome: str                # ALREADY_CLOSED | BLOCKED | PENDING | APPROVE_AND_CLOSE | CLOSE
    missing: list = field(default_factory=list)
    reason: str = ""


def describe_missing(missing: list) -> str:
    return ", ".join(MISSING_LABELS.get(m, m) for m in missing)


def can_transition(current: str, new: str) -> bool:
    return new in TRANSITIONS.get(current, set())


def evaluate_closure(facts: dict, role: str) -> ClosureDecision:
    if facts["status"] == "CLOSED":
        return ClosureDecision("ALREADY_CLOSED", reason=f"{facts['ncr_id']} is already closed.")

    work_missing = [m for m in facts["missing"] if m != "inspector_signoff"]
    if work_missing:
        return ClosureDecision(
            "BLOCKED", facts["missing"],
            f"{facts['ncr_id']} can't be closed yet. Missing: {describe_missing(facts['missing'])}.",
        )

    signoff_missing = "inspector_signoff" in facts["missing"]
    if role != "inspector":
        return ClosureDecision(
            "PENDING", facts["missing"],
            f"The work on {facts['ncr_id']} is complete, but only an inspector can close it.",
        )
    if signoff_missing:
        latest = facts.get("latest_signoff")
        if latest and latest.get("decision") == "REJECTED":
            # A previous rejection must be explicitly overturned with "approve NCR-xxx".
            return ClosureDecision(
                "BLOCKED", facts["missing"],
                f"{facts['ncr_id']} was rejected on {latest['signed_at'][:10]}"
                f"{' (' + latest['remarks'] + ')' if latest.get('remarks') else ''}. "
                f"Approve it explicitly first, e.g. 'approve {facts['ncr_id']}'.",
            )
        return ClosureDecision("APPROVE_AND_CLOSE", [], "Inspector closing counts as approval.")
    return ClosureDecision("CLOSE")
