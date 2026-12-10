"""Per-session dialogue state (Member 3 – Dialogue & rules).

One DialogueState lives for one chat session (stored in Streamlit's
st.session_state by the UI). It remembers:

* current_ncr   – the NCR the user is talking about, so "it" / "mark it
                  done" work without repeating the ID (multi-turn context)
* last_action_id – the corrective action added most recently
* pending       – an unfinished request waiting for a missing slot,
                  e.g. a new NCR that still needs a location
* last_list     – IDs from the last list query ("the first one")
* turns         – short history used for transcripts
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional


@dataclass
class PendingRequest:
    intent: str
    slots: dict = field(default_factory=dict)
    missing: str = ""            # name of the slot we asked for
    attempts: int = 0            # clarifications asked so far for this request


@dataclass
class DialogueState:
    current_ncr: Optional[str] = None
    last_action_id: Optional[int] = None
    pending: Optional[PendingRequest] = None
    last_list: list = field(default_factory=list)
    turns: list = field(default_factory=list)

    def remember_ncr(self, ncr_id: Optional[str]) -> None:
        if ncr_id and ncr_id != self.current_ncr:
            self.current_ncr = ncr_id
            self.last_action_id = None

    def clear_pending(self) -> None:
        self.pending = None

    def snapshot(self) -> dict:
        return {
            "current_ncr": self.current_ncr,
            "last_action_id": self.last_action_id,
            "pending": None if not self.pending else {
                "intent": self.pending.intent, "missing": self.pending.missing,
                "slots": dict(self.pending.slots),
            },
            "last_list": list(self.last_list),
        }
