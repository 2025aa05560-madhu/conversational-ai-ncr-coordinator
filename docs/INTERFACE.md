# Module interfaces – Group 53 NCR Closure Coordinator

Share this with the team so every module plugs into the same contract.

## 1. Data layer (Member 4) – `src/db/repository.py`  ✅ done

```python
from src.db.repository import NCRRepository, NotFoundError, ValidationError, RepositoryError

repo = NCRRepository("data/ncr.db")   # path also settable via NCR_DB_PATH env var
repo.init_schema()
```

All methods return plain `dict`s (or lists of dicts). IDs are forgiving:
`"ncr 7"`, `"NCR-007"` and `"7"` all mean `NCR-007`.

| Method | Purpose | Raises |
|---|---|---|
| `create_ncr(title, raised_by, description="", block=None, location=None, severity="medium", spec_reference=None)` | New NCR, status `OPEN`, returns the NCR | `ValidationError`, `NotFoundError` (user) |
| `get_ncr(ncr_id)` / `find_ncr(ncr_id)` | One NCR (`find_` returns `None` if missing) | `NotFoundError` |
| `list_ncrs(status=None, block=None, severity=None, older_than_days=None, open_only=False)` | Filtered list | `ValidationError` |
| `update_status(ncr_id, new_status, actor)` | Low-level status change (**rule engine decides if allowed**) | `ValidationError`, `NotFoundError` |
| `add_corrective_action(ncr_id, description, proposed_by)` | Returns action incl. `action_id` | … |
| `complete_corrective_action(action_id, completed_by)` | Marks action done | `ValidationError` if already done |
| `list_corrective_actions(ncr_id)` | All actions | |
| `add_evidence(ncr_id, kind, reference, added_by, description="")` | `kind` ∈ photo, document, test_report, note | |
| `list_evidence(ncr_id)` | | |
| `record_signoff(ncr_id, inspector, decision, remarks="")` | `decision` ∈ APPROVED, REJECTED; user must be an inspector | `ValidationError` |
| `latest_signoff(ncr_id)` | Most recent decision or `None` | |
| `get_closure_facts(ncr_id)` | **Input for the rule engine** (see below) | `NotFoundError` |
| `log_event(action, outcome, ncr_id=None, actor=None, details="")` | Record BLOCKED / PENDING / SIMULATED outcomes | |
| `list_audit(ncr_id=None, limit=100)` | Newest first | |
| `get_user(username)` / `list_users()` | Roles: site_engineer, inspector, project_manager | |

`get_closure_facts("NCR-003")` returns:

```python
{"ncr_id": "NCR-003", "status": "ACTION_COMPLETED",
 "corrective_action_count": 1, "all_actions_completed": True,
 "evidence_count": 0, "latest_signoff": None,
 "missing": ["evidence", "inspector_signoff"]}
```
`missing` can contain: `corrective_action`, `corrective_action_completed`, `evidence`, `inspector_signoff`.
Empty list = all prerequisites met.

**Error handling rule for everyone:** catch `RepositoryError` (parent of the other two) and
reply with status `FAILED` – never say "done" if a repository call raised.

Every write is already logged in `audit_log` as SUCCESS or FAILED automatically.

## 2. Dialogue manager (Member 3) – expected by `tests/test_scenarios.py`

```python
from src.dialogue.manager import DialogueManager
dm = DialogueManager(repo)                     # one per chat session
resp = dm.handle("close NCR-003", user="ravi.se")
resp.status   # "SUCCESS" | "BLOCKED" | "PENDING" | "FAILED" | "SIMULATED" | "CLARIFY" | "INFO"
resp.text     # message for the user
```
Once this file exists, the 8 scenario/negative tests stop skipping and run automatically.

## 3. NLU (Member 2) – suggested

```python
parse(text: str, context: dict) -> {"intent": str, "entities": dict, "confidence": float}
```
Intents: `raise_ncr`, `show_ncr`, `list_ncrs`, `add_action`, `complete_action`,
`add_evidence`, `signoff`, `close_ncr`, `help`, `unknown`.

## 4. UI (Member 1)
Creates one `NCRRepository` (cache with `st.cache_resource`) and one `DialogueManager` per
session (`st.session_state`), shows `resp.text` with a coloured badge for `resp.status`.
