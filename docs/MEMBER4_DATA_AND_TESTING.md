# Member 4 – Data layer & Testing

## Files I own
| File | What it does |
|---|---|
| `src/db/schema.sql` | 6 tables: users, ncr, corrective_action, evidence, signoff, audit_log (with CHECK constraints and foreign keys) |
| `src/db/repository.py` | `NCRRepository` – every database read/write, ID normalisation, typed errors, audit logging, `get_closure_facts()` for the rule engine |
| `data/seed.py` | Synthetic demo data: 5 users, 8 NCRs covering every status / use case |
| `tests/conftest.py` | Shared fixtures (in-memory DB, fixed clock) |
| `tests/test_repository.py` | Unit tests for the data layer |
| `tests/test_seed.py` | Checks the demo data supports each use case |
| `tests/test_scenarios.py` | 5 scenario + 3 negative end-to-end chatbot tests (auto-skip until dialogue manager exists) |
| `scripts/test_report.py` | Runs pytest and writes `evidence/test_results.md` for the report |

## How to run (on BITS Prayogshala)
```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
python -m data.seed --reset          # creates data/ncr.db with demo data
pytest -v                            # all tests
python scripts/test_report.py        # writes evidence/test_results.md
```
Take screenshots of: the seed output, `pytest -v` passing, and `evidence/test_results.md`.

## Design decisions (for report + video)
1. **SQLite** – zero setup, single file, enough for a single-site demo; switching to PostgreSQL later only changes the connection.
2. **Repository pattern** – only one file contains SQL, so other members never write queries and the DB can be swapped.
3. **Stores facts, does not decide** – `get_closure_facts()` reports what is missing; the rule engine (Member 3) decides to block/allow. Keeps responsibilities separate and testable.
4. **Audit log with real outcomes** – every write is logged as SUCCESS or FAILED; other modules log BLOCKED / PENDING / SIMULATED. Directly supports the brief's "never report false success" rule.
5. **Typed exceptions** – `NotFoundError`, `ValidationError`, `RepositoryError` let the bot give precise FAILED messages instead of crashing.
6. **Injectable clock** – tests fix "now", so "older than 7 days" is deterministic.
7. **Forgiving IDs** – "ncr 7" → `NCR-007`, so users do not have to type exact formats.

## Technical challenges & how the code handles them
Use whichever problem you actually ran into while running and changing this code on Prayogshala. The examiners may ask follow-up questions in a viva.
- **Failed writes must not look successful.** A failed write is rolled back, so the audit row would be lost with it. *Resolution:* `_write()` wraps every write in a transaction; on error it rolls back, then writes a FAILED audit row in a separate transaction. Test: `test_failed_write_is_audited_as_failed_not_success`.
- **Time-based queries depend on today's date.** "Older than 7 days" would give different results on different days. *Resolution:* injectable `clock`; seed data is back-dated relative to a fixed time.

## Video script (~4 min)
1. (0:30) Introduce yourself and your module; show the files in the repo tree.
2. (1:00) Open `schema.sql` – explain the tables and the CHECK constraints.
3. (1:00) Run `python -m data.seed --reset` – explain how each NCR maps to a use case.
4. (1:00) Run `pytest -v` – point at the closure-facts test and the FAILED-audit test.
5. (0:30) Describe the challenge and how you fixed it.
