"""SQLite data layer for the NCR Closure Coordinator.

Owner: Member 4 (Data & Testing)

This module is the ONLY place that talks to the database. Other modules
(NLU, dialogue manager, rule engine, UI) call NCRRepository methods and get
plain dicts back, so nobody else needs to write SQL.

Design choices
--------------
* Plain dicts are returned (not ORM objects) so results can be shown in
  Streamlit or dumped to JSON without conversion.
* Every write is recorded in ``audit_log`` with its REAL outcome
  (SUCCESS / FAILED / ...). Failed writes are logged too, which gives us
  evidence for the "no false success" requirement in D4.
* Errors are raised as typed exceptions (NotFoundError, ValidationError,
  RepositoryError) so the dialogue manager can turn them into a clear
  FAILED message instead of crashing.
* The repository stores facts; it does NOT decide whether an NCR may be
  closed. That decision belongs to the rule engine (src/rules/closure.py),
  which reads ``get_closure_facts()``.
* ``clock`` can be injected so tests can control "now" (e.g. for the
  "older than 7 days" query).
"""

from __future__ import annotations

import os
import re
import sqlite3
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Callable, Iterable, Optional

SCHEMA_PATH = Path(__file__).with_name("schema.sql")
DEFAULT_DB_PATH = os.getenv("NCR_DB_PATH", "data/ncr.db")

ROLES = ("site_engineer", "inspector", "project_manager")
SEVERITIES = ("low", "medium", "high", "critical")
STATUSES = ("OPEN", "ACTION_PROPOSED", "ACTION_COMPLETED", "PENDING_APPROVAL", "CLOSED")
EVIDENCE_KINDS = ("photo", "document", "test_report", "note")
DECISIONS = ("APPROVED", "REJECTED")
OUTCOMES = ("SUCCESS", "FAILED", "BLOCKED", "PENDING", "SIMULATED")


# --------------------------------------------------------------------------- #
# Exceptions
# --------------------------------------------------------------------------- #
class RepositoryError(Exception):
    """Database is unavailable or an unexpected SQL error happened."""


class NotFoundError(RepositoryError):
    """The requested NCR / action / user does not exist."""


class ValidationError(RepositoryError):
    """Input is invalid (unknown severity, empty title, wrong role, ...)."""


# --------------------------------------------------------------------------- #
# Helpers other modules can reuse
# --------------------------------------------------------------------------- #
_NCR_ID_RE = re.compile(r"^\s*(?:ncr)?[\s\-_#]*0*(\d{1,6})\s*$", re.IGNORECASE)


def normalize_ncr_id(raw: str) -> str:
    """Turn user-typed IDs into the canonical form.

    >>> normalize_ncr_id("ncr 7")
    'NCR-007'
    >>> normalize_ncr_id("NCR-0012")
    'NCR-012'
    >>> normalize_ncr_id("15")
    'NCR-015'
    """
    if raw is None:
        raise ValidationError("NCR id is missing.")
    match = _NCR_ID_RE.match(str(raw))
    if not match:
        raise ValidationError(f"'{raw}' is not a valid NCR id (expected e.g. NCR-007).")
    return f"NCR-{int(match.group(1)):03d}"


def normalize_block(raw: Optional[str]) -> Optional[str]:
    """'b', 'block b', 'Block B' -> 'Block B'. Other values are title-cased."""
    if raw is None or not str(raw).strip():
        return None
    text = str(raw).strip()
    m = re.fullmatch(r"(?:block\s*)?([A-Za-z0-9]{1,3})", text, re.IGNORECASE)
    if m:
        return f"Block {m.group(1).upper()}"
    return text


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


# --------------------------------------------------------------------------- #
# Repository
# --------------------------------------------------------------------------- #
class NCRRepository:
    """All database access for the project.

    Usage::

        repo = NCRRepository("data/ncr.db")   # or ":memory:" in tests
        repo.init_schema()
        ncr = repo.create_ncr("Honeycombing on column", raised_by="ravi",
                              block="B", location="Level 2, C4", severity="high")
    """

    def __init__(
        self,
        db_path: str | os.PathLike = DEFAULT_DB_PATH,
        clock: Callable[[], datetime] = _utcnow,
    ) -> None:
        self.db_path = str(db_path)
        self.clock = clock
        if self.db_path != ":memory:":
            Path(self.db_path).parent.mkdir(parents=True, exist_ok=True)
        try:
            # check_same_thread=False: Streamlit may call us from different threads.
            self.conn = sqlite3.connect(self.db_path, check_same_thread=False)
        except sqlite3.Error as exc:  # pragma: no cover - depends on OS
            raise RepositoryError(f"Cannot open database at {self.db_path}: {exc}") from exc
        self.conn.row_factory = sqlite3.Row
        self.conn.execute("PRAGMA foreign_keys = ON")

    # ----------------------------------------------------------- lifecycle --
    def init_schema(self) -> None:
        """Create tables if they do not exist (safe to call repeatedly)."""
        try:
            self.conn.executescript(SCHEMA_PATH.read_text(encoding="utf-8"))
        except sqlite3.Error as exc:
            raise RepositoryError(f"Could not create schema: {exc}") from exc

    def close(self) -> None:
        self.conn.close()

    def __enter__(self) -> "NCRRepository":
        return self

    def __exit__(self, *exc) -> None:
        self.close()

    # ------------------------------------------------------------ internals --
    def _now(self) -> str:
        return self.clock().astimezone(timezone.utc).isoformat(timespec="seconds")

    def _query(self, sql: str, params: Iterable = ()) -> list[dict]:
        try:
            return [dict(r) for r in self.conn.execute(sql, tuple(params)).fetchall()]
        except sqlite3.Error as exc:
            raise RepositoryError(f"Database read failed: {exc}") from exc

    def _query_one(self, sql: str, params: Iterable = ()) -> Optional[dict]:
        rows = self._query(sql, params)
        return rows[0] if rows else None

    def _write(self, action: str, ncr_id: Optional[str], actor: Optional[str], fn):
        """Run ``fn`` in a transaction and audit the real outcome.

        Success -> audit SUCCESS and return fn's result.
        Any error -> audit FAILED (in its own transaction) and re-raise a typed error.
        """
        try:
            with self.conn:  # commits on success, rolls back on exception
                result = fn()
                self._insert_audit(ncr_id, action, actor, "SUCCESS", _describe(result))
            return result
        except (NotFoundError, ValidationError) as exc:
            self._safe_audit(ncr_id, action, actor, "FAILED", str(exc))
            raise
        except sqlite3.IntegrityError as exc:
            self._safe_audit(ncr_id, action, actor, "FAILED", str(exc))
            raise ValidationError(f"Invalid data: {exc}") from exc
        except sqlite3.Error as exc:
            self._safe_audit(ncr_id, action, actor, "FAILED", str(exc))
            raise RepositoryError(f"Database write failed: {exc}") from exc

    def _insert_audit(self, ncr_id, action, actor, outcome, details="") -> None:
        self.conn.execute(
            "INSERT INTO audit_log (ncr_id, action, actor, outcome, details, logged_at) "
            "VALUES (?, ?, ?, ?, ?, ?)",
            (ncr_id, action, actor, outcome, details, self._now()),
        )

    def _safe_audit(self, *args) -> None:
        try:
            with self.conn:
                self._insert_audit(*args)
        except sqlite3.Error:
            pass  # never hide the original error because logging failed

    def _require_ncr(self, ncr_id: str) -> dict:
        row = self._query_one("SELECT * FROM ncr WHERE ncr_id = ?", (ncr_id,))
        if row is None:
            raise NotFoundError(f"{ncr_id} does not exist.")
        return row

    def _require_user(self, username: str) -> dict:
        row = self._query_one("SELECT * FROM users WHERE username = ?", (username,))
        if row is None:
            raise NotFoundError(f"User '{username}' does not exist.")
        return row

    def _next_ncr_id(self) -> str:
        row = self.conn.execute(
            "SELECT MAX(CAST(substr(ncr_id, 5) AS INTEGER)) AS n FROM ncr"
        ).fetchone()
        return f"NCR-{(row['n'] or 0) + 1:03d}"

    def _touch(self, ncr_id: str) -> None:
        self.conn.execute("UPDATE ncr SET updated_at = ? WHERE ncr_id = ?", (self._now(), ncr_id))

    # ---------------------------------------------------------------- users --
    def add_user(self, username: str, full_name: str, role: str) -> dict:
        if role not in ROLES:
            raise ValidationError(f"Unknown role '{role}'. Use one of {ROLES}.")

        def op():
            self.conn.execute(
                "INSERT INTO users (username, full_name, role) VALUES (?, ?, ?)",
                (username, full_name, role),
            )
            return {"username": username, "full_name": full_name, "role": role}

        return self._write("ADD_USER", None, username, op)

    def get_user(self, username: str) -> dict:
        return self._require_user(username)

    def list_users(self) -> list[dict]:
        return self._query("SELECT * FROM users ORDER BY username")

    # ------------------------------------------------------------------ NCR --
    def create_ncr(
        self,
        title: str,
        raised_by: str,
        description: str = "",
        block: Optional[str] = None,
        location: Optional[str] = None,
        severity: str = "medium",
        spec_reference: Optional[str] = None,
    ) -> dict:
        title = (title or "").strip()
        severity = (severity or "medium").strip().lower()

        def op():
            if not title:
                raise ValidationError("An NCR needs a title / short description of the defect.")
            if severity not in SEVERITIES:
                raise ValidationError(f"Unknown severity '{severity}'. Use one of {SEVERITIES}.")
            self._require_user(raised_by)
            ncr_id = self._next_ncr_id()
            now = self._now()
            self.conn.execute(
                "INSERT INTO ncr (ncr_id, title, description, block, location, severity, "
                "spec_reference, status, raised_by, raised_at, updated_at) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, 'OPEN', ?, ?, ?)",
                (ncr_id, title, description, normalize_block(block), location,
                 severity, spec_reference, raised_by, now, now),
            )
            return self._require_ncr(ncr_id)

        return self._write("CREATE_NCR", None, raised_by, op)

    def get_ncr(self, ncr_id: str) -> dict:
        """Return the NCR or raise NotFoundError. Accepts loose ids like 'ncr 7'."""
        return self._require_ncr(normalize_ncr_id(ncr_id))

    def find_ncr(self, ncr_id: str) -> Optional[dict]:
        """Like get_ncr but returns None instead of raising."""
        try:
            return self.get_ncr(ncr_id)
        except (NotFoundError, ValidationError):
            return None

    def list_ncrs(
        self,
        status: Optional[str | Iterable[str]] = None,
        block: Optional[str] = None,
        severity: Optional[str] = None,
        older_than_days: Optional[int] = None,
        open_only: bool = False,
    ) -> list[dict]:
        """Filtered list, oldest first.

        ``open_only=True`` means every status except CLOSED.
        ``older_than_days=7`` means raised more than 7 days ago.
        """
        clauses, params = [], []
        if status:
            statuses = [status] if isinstance(status, str) else list(status)
            bad = [s for s in statuses if s not in STATUSES]
            if bad:
                raise ValidationError(f"Unknown status {bad}. Use {STATUSES}.")
            clauses.append(f"status IN ({','.join('?' * len(statuses))})")
            params += statuses
        if open_only:
            clauses.append("status != 'CLOSED'")
        if block:
            clauses.append("lower(block) = lower(?)")
            params.append(normalize_block(block))
        if severity:
            if severity.lower() not in SEVERITIES:
                raise ValidationError(f"Unknown severity '{severity}'.")
            clauses.append("severity = ?")
            params.append(severity.lower())
        if older_than_days is not None:
            if older_than_days < 0:
                raise ValidationError("older_than_days cannot be negative.")
            cutoff = (self.clock() - timedelta(days=older_than_days)).astimezone(timezone.utc)
            clauses.append("raised_at < ?")
            params.append(cutoff.isoformat(timespec="seconds"))
        where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
        return self._query(f"SELECT * FROM ncr {where} ORDER BY raised_at, ncr_id", params)

    def update_status(self, ncr_id: str, new_status: str, actor: str) -> dict:
        """Low-level status change. The rule engine must decide IF this is allowed."""
        ncr_id = normalize_ncr_id(ncr_id)

        def op():
            if new_status not in STATUSES:
                raise ValidationError(f"Unknown status '{new_status}'. Use {STATUSES}.")
            self._require_ncr(ncr_id)
            self._require_user(actor)
            now = self._now()
            if new_status == "CLOSED":
                self.conn.execute(
                    "UPDATE ncr SET status = ?, updated_at = ?, closed_by = ?, closed_at = ? "
                    "WHERE ncr_id = ?",
                    (new_status, now, actor, now, ncr_id),
                )
            else:
                self.conn.execute(
                    "UPDATE ncr SET status = ?, updated_at = ?, closed_by = NULL, closed_at = NULL "
                    "WHERE ncr_id = ?",
                    (new_status, now, ncr_id),
                )
            return self._require_ncr(ncr_id)

        return self._write(f"STATUS_{new_status}", ncr_id, actor, op)

    # ---------------------------------------------------- corrective action --
    def add_corrective_action(self, ncr_id: str, description: str, proposed_by: str) -> dict:
        ncr_id = normalize_ncr_id(ncr_id)
        description = (description or "").strip()

        def op():
            if not description:
                raise ValidationError("Corrective action description is empty.")
            self._require_ncr(ncr_id)
            self._require_user(proposed_by)
            cur = self.conn.execute(
                "INSERT INTO corrective_action (ncr_id, description, proposed_by, proposed_at) "
                "VALUES (?, ?, ?, ?)",
                (ncr_id, description, proposed_by, self._now()),
            )
            self._touch(ncr_id)
            return self._query_one(
                "SELECT * FROM corrective_action WHERE action_id = ?", (cur.lastrowid,)
            )

        return self._write("ADD_CORRECTIVE_ACTION", ncr_id, proposed_by, op)

    def complete_corrective_action(self, action_id: int, completed_by: str) -> dict:
        row = self._query_one(
            "SELECT * FROM corrective_action WHERE action_id = ?", (action_id,)
        )
        ncr_id = row["ncr_id"] if row else None

        def op():
            if row is None:
                raise NotFoundError(f"Corrective action #{action_id} does not exist.")
            if row["completed"]:
                raise ValidationError(f"Corrective action #{action_id} is already completed.")
            self._require_user(completed_by)
            self.conn.execute(
                "UPDATE corrective_action SET completed = 1, completed_by = ?, completed_at = ? "
                "WHERE action_id = ?",
                (completed_by, self._now(), action_id),
            )
            self._touch(ncr_id)
            return self._query_one(
                "SELECT * FROM corrective_action WHERE action_id = ?", (action_id,)
            )

        return self._write("COMPLETE_CORRECTIVE_ACTION", ncr_id, completed_by, op)

    def list_corrective_actions(self, ncr_id: str) -> list[dict]:
        ncr_id = normalize_ncr_id(ncr_id)
        self._require_ncr(ncr_id)
        return self._query(
            "SELECT * FROM corrective_action WHERE ncr_id = ? ORDER BY action_id", (ncr_id,)
        )

    # ------------------------------------------------------------- evidence --
    def add_evidence(
        self, ncr_id: str, kind: str, reference: str, added_by: str, description: str = ""
    ) -> dict:
        ncr_id = normalize_ncr_id(ncr_id)
        kind = (kind or "").strip().lower()
        reference = (reference or "").strip()

        def op():
            if kind not in EVIDENCE_KINDS:
                raise ValidationError(f"Unknown evidence type '{kind}'. Use {EVIDENCE_KINDS}.")
            if not reference:
                raise ValidationError("Evidence reference (file name / link / note) is empty.")
            self._require_ncr(ncr_id)
            self._require_user(added_by)
            cur = self.conn.execute(
                "INSERT INTO evidence (ncr_id, kind, reference, description, added_by, added_at) "
                "VALUES (?, ?, ?, ?, ?, ?)",
                (ncr_id, kind, reference, description, added_by, self._now()),
            )
            self._touch(ncr_id)
            return self._query_one("SELECT * FROM evidence WHERE evidence_id = ?", (cur.lastrowid,))

        return self._write("ADD_EVIDENCE", ncr_id, added_by, op)

    def list_evidence(self, ncr_id: str) -> list[dict]:
        ncr_id = normalize_ncr_id(ncr_id)
        self._require_ncr(ncr_id)
        return self._query("SELECT * FROM evidence WHERE ncr_id = ? ORDER BY evidence_id", (ncr_id,))

    # -------------------------------------------------------------- sign-off --
    def record_signoff(self, ncr_id: str, inspector: str, decision: str, remarks: str = "") -> dict:
        """Store an inspector decision. Only users with role 'inspector' may sign off."""
        ncr_id = normalize_ncr_id(ncr_id)
        decision = (decision or "").strip().upper()

        def op():
            if decision not in DECISIONS:
                raise ValidationError(f"Decision must be one of {DECISIONS}.")
            self._require_ncr(ncr_id)
            user = self._require_user(inspector)
            if user["role"] != "inspector":
                raise ValidationError(
                    f"'{inspector}' is a {user['role']}; only an inspector can sign off."
                )
            cur = self.conn.execute(
                "INSERT INTO signoff (ncr_id, inspector, decision, remarks, signed_at) "
                "VALUES (?, ?, ?, ?, ?)",
                (ncr_id, inspector, decision, remarks, self._now()),
            )
            self._touch(ncr_id)
            return self._query_one("SELECT * FROM signoff WHERE signoff_id = ?", (cur.lastrowid,))

        return self._write("RECORD_SIGNOFF", ncr_id, inspector, op)

    def latest_signoff(self, ncr_id: str) -> Optional[dict]:
        ncr_id = normalize_ncr_id(ncr_id)
        self._require_ncr(ncr_id)
        return self._query_one(
            "SELECT * FROM signoff WHERE ncr_id = ? ORDER BY signoff_id DESC LIMIT 1", (ncr_id,)
        )

    # ------------------------------------------------ facts for rule engine --
    def get_closure_facts(self, ncr_id: str) -> dict:
        """Everything the rule engine needs to decide whether an NCR can close.

        Returns e.g.::

            {"ncr_id": "NCR-007", "status": "ACTION_COMPLETED",
             "corrective_action_count": 1, "all_actions_completed": True,
             "evidence_count": 0, "latest_signoff": None,
             "missing": ["evidence", "inspector_signoff"]}

        ``missing`` lists the closure prerequisites not yet met, in the order:
        corrective_action, corrective_action_completed, evidence, inspector_signoff.
        """
        ncr = self.get_ncr(ncr_id)
        nid = ncr["ncr_id"]
        actions = self._query("SELECT completed FROM corrective_action WHERE ncr_id = ?", (nid,))
        evidence_count = self._query_one(
            "SELECT COUNT(*) AS c FROM evidence WHERE ncr_id = ?", (nid,)
        )["c"]
        signoff = self.latest_signoff(nid)

        all_done = bool(actions) and all(a["completed"] for a in actions)
        missing = []
        if not actions:
            missing.append("corrective_action")
        elif not all_done:
            missing.append("corrective_action_completed")
        if evidence_count == 0:
            missing.append("evidence")
        if not signoff or signoff["decision"] != "APPROVED":
            missing.append("inspector_signoff")

        return {
            "ncr_id": nid,
            "status": ncr["status"],
            "corrective_action_count": len(actions),
            "all_actions_completed": all_done,
            "evidence_count": evidence_count,
            "latest_signoff": signoff,
            "missing": missing,
        }

    # ---------------------------------------------------------------- audit --
    def log_event(
        self,
        action: str,
        outcome: str,
        ncr_id: Optional[str] = None,
        actor: Optional[str] = None,
        details: str = "",
    ) -> None:
        """Let other modules record BLOCKED / PENDING / SIMULATED outcomes too."""
        if outcome not in OUTCOMES:
            raise ValidationError(f"Outcome must be one of {OUTCOMES}.")
        try:
            with self.conn:
                self._insert_audit(ncr_id, action, actor, outcome, details)
        except sqlite3.Error as exc:
            raise RepositoryError(f"Could not write audit log: {exc}") from exc

    def list_audit(self, ncr_id: Optional[str] = None, limit: int = 100) -> list[dict]:
        if ncr_id:
            return self._query(
                "SELECT * FROM audit_log WHERE ncr_id = ? ORDER BY log_id DESC LIMIT ?",
                (normalize_ncr_id(ncr_id), limit),
            )
        return self._query("SELECT * FROM audit_log ORDER BY log_id DESC LIMIT ?", (limit,))


def _describe(result) -> str:
    if isinstance(result, dict):
        for key in ("ncr_id", "action_id", "evidence_id", "signoff_id", "username"):
            if key in result:
                return f"{key}={result[key]}"
    return ""
