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

## 2. Dialogue manager (Member 3) – `src/dialogue/manager.py`  ✅ done

```python
from src.dialogue import DialogueManager
dm = DialogueManager(repo, llm=None)          # one per chat session
resp = dm.handle("close NCR-003", user="ravi.se")
resp.status   # "SUCCESS" | "BLOCKED" | "PENDING" | "FAILED" | "SIMULATED" | "CLARIFY" | "INFO"
resp.text     # message for the user
resp.actions  # [(description, status), ...] – every backend action with its own label
resp.intent   # intent that was handled
dm.state      # DialogueState: current_ncr, last_action_id, pending question, turns
```

Rules: `src/rules/closure.py` → `evaluate_closure(facts, role)` returns one of
`ALREADY_CLOSED`, `BLOCKED`, `PENDING`, `APPROVE_AND_CLOSE`, `CLOSE`.
Pure function, no database access.

## 3. NLU (Member 2) – `src/nlu/`  ✅ done

```python
from src.nlu import parse
r = parse("show open NCRs in Block B older than 7 days", llm=None)
r.intent      # "list_ncrs"
r.entities    # {"block": "Block B", "older_than_days": 7, "open_only": True}
r.confidence  # 0.0–1.0
r.source      # "rules" | "llm" | "none"
```
Intents: `greet_help`, `cancel`, `raise_ncr`, `show_ncr`, `list_ncrs`, `add_action`,
`complete_action`, `add_evidence`, `signoff`, `close_ncr`, `unknown`.

Optional LLM: `src/llm_client.get_llm_from_env()` returns an object with
`classify(text, intents) -> str | None`, or `None` when `LLM_API_KEY` is not set.

## 4. UI (Member 1) – `src/app.py`  ✅ done
Creates one `NCRRepository` (cached with `st.cache_resource`) and one `DialogueManager` per
browser session (`st.session_state`), shows `resp.text` with a coloured badge for
`resp.status`, lists `resp.actions`, and logs each turn with `TranscriptLogger`
(`src/logging_utils.py`).
