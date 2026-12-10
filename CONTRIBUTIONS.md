# Individual contributions – Group 53

| Member | Registration No. | Technical contribution | Video timestamp | Demonstrated component | Repository evidence |
|---|---|---|---|---|---|
| Member 1 – GARUD NILESH PRALHAD | 2025AA05754 | UI & integration | [mm:ss–mm:ss] | Streamlit app running, transcripts | `src/app.py`, `src/logging_utils.py`, `scripts/generate_transcripts.py` |
| Member 2 – D'SILVA ORVIL RANJAN RANJANA | 2025AA05499 | NLU | [mm:ss–mm:ss] | Intent/entity output on sample inputs, NLU tests | `src/nlu/`, `src/llm_client.py`, `tests/test_nlu.py` |
| Member 3 – HIMANSHU KUMAR | 2025AA05376 | Dialogue manager & rules | [mm:ss–mm:ss] | Multi-turn demo, blocked and pending closure | `src/dialogue/`, `src/rules/`, `tests/test_rules.py`, `tests/test_dialogue.py` |
| Member 4 – BOLLA MADHU BABU (Coordinator) | 2025AA05560 | Data layer & testing | [mm:ss–mm:ss] | Seed data, pytest suite, test report | `src/db/`, `data/seed.py`, `tests/`, `scripts/test_report.py` |

## Per-member details
Each member fills in their own section.

### Member 4 – BOLLA MADHU BABU (2025AA05560, Coordinator) – Data layer & testing
- **Files:** `src/db/schema.sql`, `src/db/repository.py`, `data/seed.py`, `tests/conftest.py`, `tests/test_repository.py`, `tests/test_seed.py`, `tests/test_scenarios.py`, `scripts/test_report.py`, `docs/INTERFACE.md`, `docs/MEMBER4_DATA_AND_TESTING.md`
- **What it does:** SQLite schema (6 tables with constraints), repository layer used by all other modules, closure-facts query for the rule engine, audit log of real outcomes, synthetic seed data for every use case, 55 data-layer tests and 8 end-to-end conversation tests (TS1–TS5, NEG1–NEG3), test-report generator.
- **Execution evidence:** BITS Prayogshala, 8 Dec 2026 – 55 passed, 1 skipped (`evidence/01_prayogshala_…` to `05_prayogshala_…`, `evidence/test_results_prayogshala.md`); Google Colab, 10 Dec 2026 – full `group53.ipynb` run, 133 passed (`evidence/colab/`).
- **Challenge and resolution:** [describe, in your own words, one problem you actually hit while running or changing this code]
- **AI assistance:** Claude (Anthropic) was used to generate the first version of the schema, repository, seed data, tests, test-report script and documentation, and to help with Git and Prayogshala setup. [Add what you reviewed, changed or verified yourself.]

> **How the code for Members 1–3 was produced:** the first version of these modules was
> generated with Claude (Anthropic) and committed from the `2025aa05560-madhu` account on
> 10 Dec 2026. Each member below must record, in their own words, what they then reviewed,
> changed, tested and demonstrated, and commit those changes from their own GitHub account.

### Member 1 – GARUD NILESH PRALHAD (2025AA05754) – UI & integration
- **Files:** `src/app.py`, `src/logging_utils.py`, `scripts/generate_transcripts.py`
- **What it does:** Streamlit chat UI with user/role selector, status badges and per-action labels, NCR register and audit-log tabs, conversation-context panel, transcript logging to `evidence/transcripts/` and Markdown export; script that produces the five D3 transcripts.
- **Own work (review / changes / testing):** [fill in]
- **Challenge and resolution:** [fill in, in your own words]
- **AI assistance:** Initial version generated with Claude (see note above). [Add what you changed.]

### Member 2 – D'SILVA ORVIL RANJAN RANJANA (2025AA05499) – NLU
- **Files:** `src/nlu/intent.py`, `src/nlu/entities.py`, `src/llm_client.py`, `tests/test_nlu.py`
- **What it does:** Rule-based classification of 11 intents, regex extraction of NCR id, block, location, severity, age, status filter, evidence, decision and action text; optional OpenAI-compatible LLM fallback for messages the rules can't classify.
- **Own work (review / changes / testing):** [fill in]
- **Challenge and resolution:** [fill in, in your own words]
- **AI assistance:** Initial version generated with Claude (see note above). [Add what you changed.]

### Member 3 – HIMANSHU KUMAR (2025AA05376) – Dialogue manager & rules
- **Files:** `src/dialogue/state.py`, `src/dialogue/manager.py`, `src/rules/closure.py`, `tests/test_rules.py`, `tests/test_dialogue.py`
- **What it does:** Session state for multi-turn context, one-question-at-a-time clarification with a retry limit, intent handlers, closure rule engine (blocked / pending / approve-and-close), status labels on every backend action, repository errors turned into FAILED replies.
- **Own work (review / changes / testing):** [fill in]
- **Challenge and resolution:** [fill in, in your own words]
- **AI assistance:** Initial version generated with Claude (see note above). [Add what you changed.]
