"""Dialogue manager (Member 3 – Dialogue & rules).

    from src.dialogue.manager import DialogueManager
    dm = DialogueManager(repo)                    # one per chat session
    resp = dm.handle("close NCR-003", user="meera.qc")
    resp.status   # SUCCESS | BLOCKED | PENDING | FAILED | SIMULATED | CLARIFY | INFO
    resp.text     # message for the user
    resp.actions  # [(description, status), ...] – every backend action, labelled

Flow for each turn:
    1. NLU (rules, optional LLM) -> intent + entities
    2. If an earlier request is waiting for a missing detail and this turn
       supplies it, resume that request instead of starting a new one
    3. Fill missing details from context (e.g. "it" = the current NCR)
    4. Ask ONE clarifying question if something required is still missing
    5. Apply business rules, call the repository, label every action
    6. Any repository error becomes a FAILED reply – never a false success
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Optional

from src.db.repository import NCRRepository, NotFoundError, RepositoryError, ValidationError
from src.dialogue.state import DialogueState, PendingRequest
from src.nlu import entities as ent
from src.nlu.intent import parse
from src.rules.closure import can_transition, describe_missing, evaluate_closure

MAX_CLARIFICATIONS = 2

HELP_TEXT = (
    "I help you raise, track and close construction NCRs. Try:\n"
    "• raise an NCR for honeycombing on column C4, level 2, Block A, high severity\n"
    "• show NCR-003\n"
    "• add corrective action: chip loose concrete and re-grout\n"
    "• mark it done\n"
    "• attach photo after_repair.jpg\n"
    "• approve NCR-004 (inspectors only)\n"
    "• close NCR-004\n"
    "• show open NCRs in Block B older than 7 days"
)


@dataclass
class Response:
    status: str
    text: str
    actions: list = field(default_factory=list)   # [(description, status)]
    data: dict = field(default_factory=dict)
    intent: str = ""
    nlu_source: str = ""

    def as_dict(self) -> dict:
        return {"status": self.status, "text": self.text, "actions": self.actions,
                "data": self.data, "intent": self.intent, "nlu_source": self.nlu_source}


class DialogueManager:
    def __init__(self, repo: NCRRepository, llm=None, state: Optional[DialogueState] = None):
        self.repo = repo
        self.llm = llm
        self.state = state or DialogueState()

    # ================================================================ entry ==
    def handle(self, text: str, user: str) -> Response:
        text = (text or "").strip()
        try:
            role = self.repo.get_user(user)["role"]
            resp = self._route(text, user, role)
        except NotFoundError as exc:
            resp = Response("FAILED", f"{exc} Nothing was changed.")
        except ValidationError as exc:
            resp = Response("FAILED", f"That didn't work: {exc} Nothing was changed.")
        except RepositoryError as exc:
            resp = Response(
                "FAILED",
                "There is a problem with the database, so I could not complete that. "
                f"Nothing was changed. (Detail: {exc})",
            )
        self.state.turns.append({
            "time": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "user": user, "input": text, "intent": resp.intent,
            "status": resp.status, "reply": resp.text, "actions": resp.actions,
        })
        return resp

    # ============================================================== routing ==
    def _route(self, text: str, user: str, role: str) -> Response:
        nlu = parse(text, context=self.state.snapshot(), llm=self.llm)
        slots = dict(nlu.entities)
        intent = nlu.intent
        pending = self.state.pending

        if intent == "cancel":
            had = pending is not None
            self.state.clear_pending()
            return self._r("INFO", "OK, cancelled." if had else "Nothing to cancel.", intent)

        # A bare "NCR-001" while a question is open answers that question (or
        # switches it to that NCR) instead of starting a new 'show' request.
        bare_id = intent == "show_ncr" and len(text.split()) <= 3
        # Resume an unfinished request if this turn answers its question.
        if pending and (intent == "unknown" or intent == pending.intent or bare_id):
            merged = dict(pending.slots)
            merged.update({k: v for k, v in slots.items() if v})
            self._fill_answer(pending, merged, text)
            slots, intent = merged, pending.intent
            slots["_attempts"] = pending.attempts
            self.state.clear_pending()
        elif pending and intent != "unknown":
            self.state.clear_pending()  # user moved on to something new

        handler = getattr(self, f"_do_{intent}", None)
        if handler is None:
            return self._unknown(text)
        resp = handler(slots, text, user, role)
        resp.intent = resp.intent or intent
        resp.nlu_source = nlu.source
        return resp

    def _fill_answer(self, pending: PendingRequest, slots: dict, text: str) -> None:
        """Interpret a reply to a clarification question."""
        missing = pending.missing
        if missing != "ncr_id" and ent.extract_ncr_id(text) and len(text.split()) <= 3:
            return  # user only changed which NCR; the question will be asked again
        if missing == "title":
            slots["title"] = ent.extract_title(text)
        elif missing == "location" and not (slots.get("block") or slots.get("location")):
            if text and len(text.split()) <= 8 and ent.is_meaningful(text):
                slots["location"] = text.strip(" .")
        elif missing == "description":
            desc = ent.extract_action_text(text) or text.strip(" .")
            slots["description"] = desc if ent.is_meaningful(desc) else None
        elif missing == "evidence_ref" and not ent.is_meaningful(text) and \
                not (ent.FILE_RE.search(text) or ent.URL_RE.search(text)):
            slots["evidence_ref"] = None
        elif missing == "evidence_ref":
            ev = ent.extract_evidence(text)
            slots["evidence_ref"] = ev["evidence_ref"] or text.strip() or None
            slots["evidence_kind"] = slots.get("evidence_kind") or ev["evidence_kind"] or "note"
        elif missing == "decision":
            slots["decision"] = ent.extract_decision(text)

    # ============================================================== helpers ==
    @staticmethod
    def _r(status, text, intent="", actions=None, data=None) -> Response:
        return Response(status, text, actions or [], data or {}, intent)

    def _ask(self, intent: str, slots: dict, missing: str, question: str) -> Response:
        attempts = slots.pop("_attempts", 0) + 1
        if attempts > MAX_CLARIFICATIONS:
            self.state.clear_pending()
            return self._r("CLARIFY",
                           "I still don't have what I need, so I've dropped that request. "
                           "Type 'help' to see examples.", intent)
        self.state.pending = PendingRequest(intent, {k: v for k, v in slots.items()
                                                     if not k.startswith("_")},
                                            missing, attempts)
        return self._r("CLARIFY", question, intent)

    def _ncr_for(self, slots: dict) -> Optional[str]:
        ncr_id = slots.get("ncr_id") or self.state.current_ncr
        return ncr_id

    def _age_days(self, raised_at: str) -> int:
        raised = datetime.fromisoformat(raised_at)
        return max(0, (self.repo.clock() - raised).days)

    def _summary_line(self, n: dict) -> str:
        where = ", ".join(x for x in (n.get("block"), n.get("location")) if x) or "location not set"
        return (f"{n['ncr_id']} · {n['status']} · {where} · {n['severity']} · {n['title']} "
                f"({self._age_days(n['raised_at'])} days old)")

    # ============================================================= intents ==
    def _do_greet_help(self, slots, text, user, role) -> Response:
        return self._r("INFO", f"Hello! You are signed in as {user} ({role.replace('_', ' ')}).\n"
                       + HELP_TEXT)

    def _unknown(self, text: str) -> Response:
        if not text:
            return self._r("CLARIFY", "I didn't receive a message. What would you like to do? "
                           "Type 'help' for examples.", "unknown")
        return self._r("CLARIFY", "Sorry, I didn't understand that. Could you rephrase? "
                       "For example 'show NCR-003', 'close NCR-004', or type 'help' for more.",
                       "unknown")

    def _do_unknown(self, slots, text, user, role) -> Response:
        return self._unknown(text)

    # ------------------------------------------------------------- raise --
    def _do_raise_ncr(self, slots, text, user, role) -> Response:
        if "title" not in slots:
            slots["title"] = ent.extract_title(text)
        if not slots.get("title"):
            return self._ask("raise_ncr", slots, "title",
                             "Sure. What is the defect? Describe it briefly, with where it is "
                             "(block, level, element) and how severe it is.")
        if not (slots.get("block") or slots.get("location")):
            return self._ask("raise_ncr", slots, "location",
                             f"Where is '{slots['title']}'? Give the block and/or level/element, "
                             "e.g. 'Block A, level 2, column C4'.")
        severity_note = ""
        if not slots.get("severity"):
            slots["severity"] = "medium"
            severity_note = " Severity was not given, so I set it to medium – tell me if that's wrong."
        ncr = self.repo.create_ncr(
            title=slots["title"], raised_by=user, block=slots.get("block"),
            location=slots.get("location"), severity=slots["severity"],
            description=text,
        )
        self.state.remember_ncr(ncr["ncr_id"])
        return self._r(
            "SUCCESS",
            f"Created {ncr['ncr_id']}: {ncr['title']} – "
            f"{', '.join(x for x in (ncr['block'], ncr['location']) if x)}, severity {ncr['severity']}. "
            f"Status: OPEN.{severity_note}\nNext: add a corrective action.",
            actions=[(f"Create {ncr['ncr_id']}", "SUCCESS")], data={"ncr": ncr},
        )

    # -------------------------------------------------------------- show --
    def _do_show_ncr(self, slots, text, user, role) -> Response:
        ncr_id = self._ncr_for(slots)
        if not ncr_id:
            return self._ask("show_ncr", slots, "ncr_id", "Which NCR? For example: NCR-003.")
        ncr = self.repo.get_ncr(ncr_id)
        facts = self.repo.get_closure_facts(ncr_id)
        actions = self.repo.list_corrective_actions(ncr_id)
        evidence = self.repo.list_evidence(ncr_id)
        self.state.remember_ncr(ncr["ncr_id"])
        lines = [self._summary_line(ncr)]
        if ncr.get("spec_reference"):
            lines.append(f"Spec: {ncr['spec_reference']}")
        for a in actions:
            lines.append(f"Action #{a['action_id']}: {a['description']} – "
                         f"{'done' if a['completed'] else 'not done'}")
        for e in evidence:
            lines.append(f"Evidence: {e['kind']} – {e['reference']}")
        if facts["latest_signoff"]:
            s = facts["latest_signoff"]
            lines.append(f"Latest sign-off: {s['decision']} by {s['inspector']}"
                         f"{' – ' + s['remarks'] if s['remarks'] else ''}")
        if ncr["status"] == "CLOSED":
            lines.append(f"Closed by {ncr['closed_by']} on {ncr['closed_at'][:10]}.")
        elif facts["missing"]:
            lines.append(f"Still needed before closure: {describe_missing(facts['missing'])}.")
        else:
            lines.append("Ready to close.")
        return self._r("INFO", "\n".join(lines), data={"ncr": ncr, "facts": facts})

    # -------------------------------------------------------------- list --
    def _do_list_ncrs(self, slots, text, user, role) -> Response:
        filters = {k: slots[k] for k in ("status", "block", "severity", "older_than_days", "open_only")
                   if slots.get(k)}
        rows = self.repo.list_ncrs(**filters)
        self.state.last_list = [r["ncr_id"] for r in rows]
        desc = []
        if filters.get("open_only"):
            desc.append("open")
        if filters.get("severity"):
            desc.append(filters["severity"]+"-severity")
        noun = "NCR" if len(rows) == 1 else "NCRs"
        label = " ".join(desc + [noun])
        if filters.get("status"):
            label += " with status " + filters["status"].replace("_", " ").lower()
        if filters.get("block"):
            label += f" in {filters['block']}"
        if filters.get("older_than_days") is not None:
            label += f" older than {filters['older_than_days']} days"
        if len(rows) == 1:
            self.state.remember_ncr(rows[0]["ncr_id"])
        if not rows:
            return self._r("INFO", f"No {label} found.", data={"ncrs": [], "filters": filters})
        body = "\n".join(self._summary_line(r) for r in rows)
        return self._r("INFO", f"{len(rows)} {label}:\n{body}", data={"ncrs": rows, "filters": filters})

    # ------------------------------------------------------- add action --
    def _do_add_action(self, slots, text, user, role) -> Response:
        if not slots.get("description"):
            slots["description"] = ent.extract_action_text(text)
        ncr_id = self._ncr_for(slots)
        if not ncr_id:
            return self._ask("add_action", slots, "ncr_id",
                             "Which NCR is this corrective action for? For example: NCR-002.")
        ncr = self.repo.get_ncr(ncr_id)
        if ncr["status"] == "CLOSED":
            self.repo.log_event("ADD_CORRECTIVE_ACTION", "BLOCKED", ncr["ncr_id"], user, "NCR closed")
            return self._r("BLOCKED", f"{ncr['ncr_id']} is already closed, so no new actions can be "
                           "added. Which open NCR did you mean?",
                           actions=[("Add corrective action", "BLOCKED")])
        if not slots.get("description"):
            slots["ncr_id"] = ncr["ncr_id"]
            return self._ask("add_action", slots, "description",
                             f"What is the corrective action for {ncr['ncr_id']}?")
        action = self.repo.add_corrective_action(ncr["ncr_id"], slots["description"], user)
        done = [(f"Add corrective action #{action['action_id']} to {ncr['ncr_id']}", "SUCCESS")]
        status = ncr["status"]
        if can_transition(status, "ACTION_PROPOSED") and status == "OPEN":
            self.repo.update_status(ncr["ncr_id"], "ACTION_PROPOSED", user)
            status = "ACTION_PROPOSED"
            done.append(("Status → ACTION_PROPOSED", "SUCCESS"))
        self.state.remember_ncr(ncr["ncr_id"])
        self.state.last_action_id = action["action_id"]
        return self._r("SUCCESS",
                       f"Added corrective action #{action['action_id']} to {ncr['ncr_id']}: "
                       f"\"{action['description']}\". Status: {status}.\n"
                       "When the work is finished, say 'mark it done'.",
                       actions=done, data={"action": action})

    # -------------------------------------------------- complete action --
    def _do_complete_action(self, slots, text, user, role) -> Response:
        ncr_id = self._ncr_for(slots)
        if not ncr_id:
            return self._ask("complete_action", slots, "ncr_id",
                             "Which NCR's corrective action is done? For example: NCR-002.")
        ncr = self.repo.get_ncr(ncr_id)
        nid = ncr["ncr_id"]
        actions = self.repo.list_corrective_actions(nid)
        if not actions:
            self.repo.log_event("COMPLETE_CORRECTIVE_ACTION", "BLOCKED", nid, user, "no action")
            self.state.remember_ncr(nid)
            return self._r("BLOCKED", f"{nid} has no corrective action yet, so there is nothing to "
                           "mark as done. Add one first, e.g. 'add corrective action: …'.",
                           actions=[("Complete corrective action", "BLOCKED")])
        open_actions = [a for a in actions if not a["completed"]]
        if not open_actions:
            self.state.remember_ncr(nid)
            return self._r("INFO", f"All corrective actions on {nid} are already marked done.")
        target = next((a for a in open_actions if a["action_id"] == self.state.last_action_id),
                      open_actions[-1])
        self.repo.complete_corrective_action(target["action_id"], user)
        done = [(f"Complete action #{target['action_id']}", "SUCCESS")]
        remaining = len(open_actions) - 1
        status = ncr["status"]
        if remaining == 0 and status in ("OPEN", "ACTION_PROPOSED"):
            self.repo.update_status(nid, "ACTION_COMPLETED", user)
            status = "ACTION_COMPLETED"
            done.append(("Status → ACTION_COMPLETED", "SUCCESS"))
        self.state.remember_ncr(nid)
        self.state.last_action_id = target["action_id"]
        nxt = (f"{remaining} more action(s) still open." if remaining else
               "Next: attach evidence, e.g. 'attach photo after_repair.jpg'.")
        return self._r("SUCCESS", f"Marked action #{target['action_id']} on {nid} as done "
                       f"(\"{target['description']}\"). Status: {status}.\n{nxt}", actions=done)

    # ------------------------------------------------------- evidence --
    def _do_add_evidence(self, slots, text, user, role) -> Response:
        if not slots.get("evidence_ref"):
            ev = ent.extract_evidence(text)
            slots["evidence_ref"] = ev["evidence_ref"]
            slots["evidence_kind"] = slots.get("evidence_kind") or ev["evidence_kind"]
        ncr_id = self._ncr_for(slots)
        if not ncr_id:
            return self._ask("add_evidence", slots, "ncr_id",
                             "Which NCR is this evidence for? For example: NCR-003.")
        if not slots.get("evidence_ref"):
            slots["ncr_id"] = ncr_id
            return self._ask("add_evidence", slots, "evidence_ref",
                             f"What should I attach to {ncr_id}? Give a file name, link or short "
                             "note, e.g. 'photo after_repair.jpg'.")
        ncr = self.repo.get_ncr(ncr_id)
        if ncr["status"] == "CLOSED":
            self.repo.log_event("ADD_EVIDENCE", "BLOCKED", ncr["ncr_id"], user, "NCR closed")
            return self._r("BLOCKED", f"{ncr['ncr_id']} is already closed.",
                           actions=[("Attach evidence", "BLOCKED")])
        kind = slots.get("evidence_kind") or "note"
        ev = self.repo.add_evidence(ncr["ncr_id"], kind, slots["evidence_ref"], user)
        self.state.remember_ncr(ncr["ncr_id"])
        facts = self.repo.get_closure_facts(ncr["ncr_id"])
        nxt = ("Still needed before closure: " + describe_missing(facts["missing"]) + "."
               if facts["missing"] else "All prerequisites are met – it can be closed.")
        return self._r(
            "SUCCESS",
            f"Recorded {kind.replace('_', ' ')} '{ev['reference']}' as evidence on {ncr['ncr_id']}. "
            f"The file itself was not uploaded – only its reference is stored.\n{nxt}",
            actions=[(f"Record evidence on {ncr['ncr_id']}", "SUCCESS"),
                     ("Upload / check the file", "SIMULATED")],
        )

    # -------------------------------------------------------- sign-off --
    def _do_signoff(self, slots, text, user, role) -> Response:
        ncr_id = self._ncr_for(slots)
        if role != "inspector":
            self.repo.log_event("RECORD_SIGNOFF", "BLOCKED", ncr_id, user, f"role={role}")
            return self._r("BLOCKED", f"Only an inspector can approve or reject an NCR. You are "
                           f"signed in as {user} ({role.replace('_', ' ')}).",
                           actions=[("Record sign-off", "BLOCKED")])
        if not ncr_id:
            return self._ask("signoff", slots, "ncr_id", "Which NCR are you signing off? e.g. NCR-004.")
        if not slots.get("decision"):
            slots["ncr_id"] = ncr_id
            return self._ask("signoff", slots, "decision",
                             f"Do you approve or reject {ncr_id}?")
        facts = self.repo.get_closure_facts(ncr_id)
        nid = facts["ncr_id"]
        self.state.remember_ncr(nid)
        if facts["status"] == "CLOSED":
            return self._r("INFO", f"{nid} is already closed.")
        work_missing = [m for m in facts["missing"] if m != "inspector_signoff"]
        if slots["decision"] == "APPROVED" and work_missing:
            self.repo.log_event("RECORD_SIGNOFF", "BLOCKED", nid, user, ",".join(work_missing))
            return self._r("BLOCKED", f"{nid} can't be approved yet. Missing: "
                           f"{describe_missing(work_missing)}.",
                           actions=[("Record approval", "BLOCKED")])
        remarks = slots.get("remarks", "")
        self.repo.record_signoff(nid, user, slots["decision"], remarks)
        if slots["decision"] == "APPROVED":
            return self._r("SUCCESS", f"{nid} approved by {user}. Say 'close {nid}' to close it.",
                           actions=[(f"Record approval on {nid}", "SUCCESS")])
        return self._r("SUCCESS", f"{nid} rejected by {user}"
                       f"{' – ' + remarks if remarks else ''}. It stays open and needs a new "
                       "approval before it can be closed.",
                       actions=[(f"Record rejection on {nid}", "SUCCESS")])

    # ------------------------------------------------------------ close --
    def _do_close_ncr(self, slots, text, user, role) -> Response:
        ncr_id = self._ncr_for(slots)
        if not ncr_id:
            return self._ask("close_ncr", slots, "ncr_id", "Which NCR do you want to close? e.g. NCR-004.")
        facts = self.repo.get_closure_facts(ncr_id)
        nid = facts["ncr_id"]
        self.state.remember_ncr(nid)
        decision = evaluate_closure(facts, role)

        if decision.outcome == "ALREADY_CLOSED":
            return self._r("INFO", decision.reason)

        if decision.outcome == "BLOCKED":
            self.repo.log_event("CLOSE_NCR", "BLOCKED", nid, user, ",".join(decision.missing))
            hints = {
                "corrective_action": "add a corrective action",
                "corrective_action_completed": "mark the corrective action done",
                "evidence": "attach evidence (e.g. 'attach photo after_repair.jpg')",
                "inspector_signoff": "get an inspector's approval",
            }
            steps = "; ".join(hints[m] for m in decision.missing if m in hints)
            return self._r("BLOCKED", f"{decision.reason}\nTo continue: {steps}.",
                           actions=[(f"Close {nid}", "BLOCKED")], data={"facts": facts})

        if decision.outcome == "PENDING":
            done = []
            if facts["status"] != "PENDING_APPROVAL":
                self.repo.update_status(nid, "PENDING_APPROVAL", user)
                done.append(("Status → PENDING_APPROVAL", "SUCCESS"))
            self.repo.log_event("CLOSE_NCR", "PENDING", nid, user, "awaiting inspector")
            done.append(("Notify inspectors", "SIMULATED"))
            return self._r("PENDING",
                           f"{decision.reason} {nid} is now PENDING APPROVAL. Inspectors were "
                           "notified (simulated – no real message was sent).",
                           actions=done, data={"facts": facts})

        done = []
        if decision.outcome == "APPROVE_AND_CLOSE":
            self.repo.record_signoff(nid, user, "APPROVED", "Approved at closure")
            done.append((f"Record approval on {nid}", "SUCCESS"))
        closed = self.repo.update_status(nid, "CLOSED", user)
        done.append((f"Close {nid}", "SUCCESS"))
        return self._r("SUCCESS", f"{nid} is now CLOSED by {user} on {closed['closed_at'][:10]}. "
                       "Corrective action, evidence and inspector approval are all on record.",
                       actions=done, data={"ncr": closed})
