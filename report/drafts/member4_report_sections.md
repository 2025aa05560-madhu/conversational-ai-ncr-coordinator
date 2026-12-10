# Report sections – Member 4 (Data layer & Testing)

Draft text for the Group 53 Phase I report. Paste each section into the shared report under
the heading shown. Items in *[brackets]* must be filled in after integration.

---

## D2.x Data storage and dialogue-state persistence

### Storage technology
The system stores all NCR data in a single **SQLite** database (`data/ncr.db`). SQLite was chosen
because it needs no server, is part of the Python standard library, keeps the whole data set in one
file that can be reset for demos, and is sufficient for a single-site prototype with one active user
at a time. All database access is isolated in one module, `src/db/repository.py`, so moving to
PostgreSQL in Phase II would change only the connection code.

### Data model

| Table | Purpose | Key fields |
|---|---|---|
| `users` | People who talk to the bot | `username`, `role` (site_engineer / inspector / project_manager) |
| `ncr` | One row per non-conformance report | `ncr_id` (NCR-001…), `title`, `block`, `location`, `severity`, `spec_reference`, `status`, `raised_by`, `closed_by` |
| `corrective_action` | Fixes proposed and completed | `ncr_id`, `description`, `completed`, `completed_by` |
| `evidence` | Proof attached to an NCR | `ncr_id`, `kind` (photo / document / test_report / note), `reference` |
| `signoff` | Inspector decisions | `ncr_id`, `inspector`, `decision` (APPROVED / REJECTED), `remarks` |
| `audit_log` | Every write and its real outcome | `action`, `actor`, `outcome` (SUCCESS / FAILED / BLOCKED / PENDING / SIMULATED) |

Integrity is enforced in the database itself: `CHECK` constraints restrict roles, severities,
statuses, evidence types and decisions to valid values, and foreign keys prevent evidence, actions or
sign-offs from referring to an NCR that does not exist.

**NCR status lifecycle:** `OPEN → ACTION_PROPOSED → ACTION_COMPLETED → PENDING_APPROVAL → CLOSED`

### Repository interface
Other modules never write SQL. They call `NCRRepository` methods, which return plain Python
dictionaries. The main methods are `create_ncr`, `get_ncr`, `list_ncrs` (filters: status, block,
severity, age, open only), `add_corrective_action`, `complete_corrective_action`, `add_evidence`,
`record_signoff` (rejected unless the user is an inspector), `get_closure_facts` and `log_event`.
The full contract is in `docs/INTERFACE.md`.

User-typed identifiers are normalised so the user does not need an exact format: `ncr 7`, `7` and
`NCR-007` all refer to `NCR-007`; `b` and `block b` both mean `Block B`.

### Separation between data and business rules
The repository stores facts but does not decide whether an NCR may be closed.
`get_closure_facts(ncr_id)` returns what is still missing, for example:

```
{"ncr_id": "NCR-003", "status": "ACTION_COMPLETED",
 "evidence_count": 0, "latest_signoff": None,
 "missing": ["evidence", "inspector_signoff"]}
```

The rule engine uses this to return BLOCKED, PENDING or SUCCESS. Keeping the rule separate from
storage means each can be tested on its own.

### Error handling and truthful status reporting
Every write runs inside a transaction. If it succeeds, an audit row with outcome `SUCCESS` is
written in the same transaction. If it fails, the transaction is rolled back (so nothing is
half-saved) and a separate audit row with outcome `FAILED` is written. Errors are raised as typed
exceptions: `NotFoundError` (e.g. NCR-999), `ValidationError` (e.g. unknown severity, non-inspector
sign-off) and `RepositoryError` (database unavailable or corrupt). The dialogue manager turns these
into a clear FAILED message instead of crashing, so the bot never reports a false success.

### Dialogue-state persistence
*[Member 3 to complete: how session state (current NCR, pending slots, user role) is held —
e.g. in `st.session_state` per browser session — and which parts are written to the database.]*
Persistent facts (NCRs, actions, evidence, sign-offs, audit log) live in SQLite and survive
restarts; this is verified by `test_file_database_persists_between_connections`.

### Synthetic demo data
`data/seed.py` loads 5 synthetic users and 8 NCRs. No real people, sites or projects are used.
Each NCR is set up to demonstrate a use case:

| NCR | State | Used for |
|---|---|---|
| NCR-001 | OPEN | UC1/UC2 – raise and update; multi-turn reference |
| NCR-002 | ACTION_PROPOSED | Completing an action |
| NCR-003 | Action done, **no evidence** | UC3 – closure must be BLOCKED |
| NCR-004 | Action + evidence, no sign-off | UC4 – PENDING approval |
| NCR-005 | Inspector REJECTED once | Rejected sign-off still blocks closure |
| NCR-006 | CLOSED | Fully closed example |
| NCR-007 | OPEN, Block B, 10 days old | UC5 – appears in "older than 7 days" |
| NCR-008 | OPEN, Block B, 2 days old | UC5 – must NOT appear |

---

## D4. Testing and limitations

### Test environment
All tests were run on **BITS Prayogshala** (JupyterLab, Linux 6.8, Python 3.12.3, pytest 9.2.0) on
8 December 2026. Commands:

```
python3 -m data.seed --reset
python3 -m pytest -v
python3 scripts/test_report.py      # writes evidence/test_results.md
```

Screenshots: `evidence/01_prayogshala_seed_data.png` to `evidence/05_prayogshala_test_report_part2.png`.
Full per-test results: `evidence/test_results_prayogshala.md`.

### Summary

| Suite | File | Tests | Result (8 Dec 2026) |
|---|---|---|---|
| Data layer unit tests | `tests/test_repository.py` | 50 | 50 passed |
| Demo data checks | `tests/test_seed.py` | 5 | 5 passed |
| End-to-end conversation tests | `tests/test_scenarios.py` | 8 | Skipped – dialogue manager not yet integrated *[re-run after integration]* |
| **Total** | | **63** | **55 passed, 0 failed, 1 module skipped** |

### Scenario tests (end-to-end)

| ID | Scenario | Input | Expected result | Actual result | Pass |
|---|---|---|---|---|---|
| TS1 | Vague request → clarification (UC1) | "I want to raise an NCR", then defect details | First reply CLARIFY and no NCR created; after details, SUCCESS and one new NCR | *[after integration]* | *[ ]* |
| TS2 | **Multi-turn context** (UC2) | "show NCR-001" → "add corrective action: … re-grout" → "mark it done" | Action saved on NCR-001 and marked done; bot does not ask which NCR | *[after integration]* | *[ ]* |
| TS3 | Closure blocked (UC3) | Inspector: "close NCR-003" | BLOCKED; reply mentions missing evidence; NCR-003 not closed | *[after integration]* | *[ ]* |
| TS4 | Non-inspector close (UC4) | Site engineer: "close NCR-004" | PENDING approval; NCR-004 not closed | *[after integration]* | *[ ]* |
| TS5 | Filtered query (UC5) | "show open NCRs in Block B older than 7 days" | Lists NCR-007 (and NCR-005), not NCR-008 | *[after integration]* | *[ ]* |

### Negative and edge-case tests

| ID | Scenario | Input / condition | Expected result | Actual result | Pass |
|---|---|---|---|---|---|
| NEG1 | Invalid input | "close NCR-999" | FAILED, message names NCR-999; no crash | *[after integration]* | *[ ]* |
| NEG2 | **Graceful failure** – database unavailable | Connection closed, then "close NCR-004" | FAILED; reply never claims success | *[after integration]* | *[ ]* |
| NEG3 | Empty / nonsense input | "", "   ", "asdfgh qwerty" | CLARIFY / INFO; no crash | *[after integration]* | *[ ]* |

### Data-layer tests that support these scenarios (already passing)

| Requirement | Test | Expected | Actual |
|---|---|---|---|
| Closure prerequisites detected | `test_closure_facts_progress_to_nothing_missing` | Missing list shrinks to empty as action, evidence and approval are added | ✔ Passed |
| Rejected sign-off still blocks | `test_rejected_signoff_still_counts_as_missing` | NCR-005 still missing `inspector_signoff` | ✔ Passed |
| Only inspectors sign off | `test_only_inspector_can_sign_off` | Site engineer rejected, inspector accepted | ✔ Passed |
| Age and block filter | `test_list_open_ncrs_in_block_older_than_7_days` | NCR-007 included, NCR-008 excluded | ✔ Passed |
| Missing record | `test_get_missing_ncr_raises_not_found` | `NotFoundError` for NCR-999 | ✔ Passed |
| No false success | `test_failed_write_is_audited_as_failed_not_success` | Failed write logged FAILED, nothing saved | ✔ Passed |
| Database unavailable | `test_closed_database_raises_repository_error_not_crash` | `RepositoryError`, no crash | ✔ Passed |
| Corrupt database | `test_corrupt_database_file_raises_repository_error` | `RepositoryError`, no crash | ✔ Passed |
| Data persists | `test_file_database_persists_between_connections` | NCR readable after reconnect | ✔ Passed |
| Loose IDs accepted | `test_normalize_ncr_id_accepts_loose_formats` (5 cases) | "ncr 7" → NCR-007 etc. | ✔ Passed |

### Reproducibility

| Item | Value |
|---|---|
| Python | 3.12.3 |
| pytest | 9.2.0 |
| SQLite | bundled with Python |
| LLM model ID | *[Member 2]* |
| Other libraries | see `requirements.txt` |
| Random seeds | Not applicable – tests use a fixed clock (1 Dec 2026, 09:00 UTC) so time-based results are repeatable |

### Limitations
1. **Single-site, single-user prototype.** SQLite handles one writer at a time; concurrent users on
   a real site would need a server database.
2. **No real authentication.** The user picks a synthetic demo identity; roles are trusted, not verified.
3. **Evidence is a reference only.** File names or links are stored, but photos and documents are
   not uploaded, checked or analysed (photo analysis is planned for Phase II).
4. **Status order is not enforced in the database.** The repository accepts any valid status; the
   rule engine is responsible for allowed transitions, so a bug there could skip a stage.
5. **English only**, and only the defect vocabulary covered by the NLU module.
6. **Synthetic data only.** Seed NCRs and standards references are illustrative and were not
   validated against a real project.
7. **End-to-end tests depend on integration.** The 8 conversation tests exist but could not run
   until the dialogue manager was merged. *[Update after the final run.]*
8. *[Add any LLM-related limitations found by Member 2, e.g. misclassified intents.]*
