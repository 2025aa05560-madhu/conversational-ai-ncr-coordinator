# Individual contributions – Group 53

| Member | Registration No. | Technical contribution | Video timestamp | Demonstrated component | Repository evidence |
|---|---|---|---|---|---|
| Member 1 – [Name] | [Reg] | UI & integration | [mm:ss–mm:ss] | [Execution] | [Commits / files] |
| Member 2 – [Name] | [Reg] | NLU | [mm:ss–mm:ss] | [Execution] | [Commits / files] |
| Member 3 – [Name] | [Reg] | Dialogue manager & rules | [mm:ss–mm:ss] | [Execution] | [Commits / files] |
| Member 4 – [Name] | 2025AA05560 | Data layer & testing | [mm:ss–mm:ss] | Seed data, pytest suite, test report | `src/db/`, `data/seed.py`, `tests/`, `scripts/test_report.py` |

## Per-member details
Each member fills in their own section.

### Member 4 – Data layer & testing
- **Files:** `src/db/schema.sql`, `src/db/repository.py`, `data/seed.py`, `tests/conftest.py`, `tests/test_repository.py`, `tests/test_seed.py`, `tests/test_scenarios.py`, `scripts/test_report.py`, `docs/INTERFACE.md`, `docs/MEMBER4_DATA_AND_TESTING.md`
- **What it does:** SQLite schema (6 tables with constraints), repository layer used by all other modules, closure-facts query for the rule engine, audit log of real outcomes, synthetic seed data for every use case, 55 data-layer tests and 8 end-to-end conversation tests, test-report generator.
- **Execution evidence:** run on BITS Prayogshala on 8 Dec 2026 – 55 passed, 1 skipped (`evidence/01_…` to `evidence/05_…`, `evidence/test_results_prayogshala.md`).
- **Challenge and resolution:** [describe, in your own words, one problem you actually hit while running or changing this code]
- **AI assistance:** Claude (Anthropic) was used to generate the first version of the schema, repository, seed data, tests, test-report script and documentation, and to help with Git and Prayogshala setup. [Add what you reviewed, changed or verified yourself.]

### Member 1 – UI & integration
- **Files:**
- **Challenge and resolution:**
- **AI assistance:**

### Member 2 – NLU
- **Files:**
- **Challenge and resolution:**
- **AI assistance:**

### Member 3 – Dialogue manager & rules
- **Files:**
- **Challenge and resolution:**
- **AI assistance:**
