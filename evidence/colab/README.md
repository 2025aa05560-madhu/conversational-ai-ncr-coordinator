# group53.ipynb – Google Colab run, 10 Dec 2026

BITS Prayogshala was unavailable on 10 Dec 2026, so this full run was done in Google Colab with the same notebook and commands.

Full run of `group53.ipynb` (commit `7667b77`) with **Runtime → Run all** on a fresh Colab
runtime. Run by the coordinator, BOLLA MADHU BABU (2025AA05560), as group evidence that every
module works together. Each member still demonstrates their own module in their video segment.

Earlier run on **BITS Prayogshala** (8 Dec 2026, data layer, 55 passed): `evidence/01_prayogshala_…`
to `05_prayogshala_…` and `evidence/test_results_prayogshala.md`.

Environment: Google Colab, Python 3.13.18, pytest 9.2.0, Streamlit 1.68.0.

| File | Section | Result |
|---|---|---|
| `01_notebook_header_team.jpg` | Title, team and module map | – |
| `02_setup_versions.jpg` | 1. Setup | Clone, install, versions |
| `03_member4_data_layer_55_passed.jpg` | 2. Member 4 – Data layer | Tables, filtered query, closure facts, failed write logged FAILED; **55 passed** |
| `04_member2_nlu_38_passed.jpg` | 3. Member 2 – NLU | Intents and entities for 10 sample messages; **38 passed** |
| `05_member3_closure_rules.jpg` | 4. Member 3 – Rules | BLOCKED / PENDING / APPROVE_AND_CLOSE / ALREADY_CLOSED |
| `06_member3_multi_turn_conversation.jpg` | 4. Member 3 – Dialogue | 7-turn conversation, NCR-001 raised to closed, every action labelled |
| `07_member3_dialogue_32_passed.jpg` | 4. Member 3 – Tests | **32 passed** |
| `08_member1_streamlit_ui_blocked_pending_success.jpg` | 5. Member 1 – UI | Real Streamlit app (AppTest): BLOCKED → PENDING APPROVAL → SUCCESS, no app exceptions |
| `09_d4_scenario_tests_8_passed.jpg` | 6. D4 scenarios | TS1–TS5 and NEG1–NEG3: **8 passed** |
| `10_full_suite_133_passed.jpg` | 6. Full suite | **133 passed**, test report written |
