# Construction Inspection NCR Closure Coordinator

**Conversational AI (S1-26_AIMLCZG521) – Assignment 1, Phase I · Group 53**
BITS Pilani WILP · M.Tech AIML

| Member | Registration No. | Module |
|---|---|---|
| GARUD NILESH PRALHAD | 2025AA05754 | Member 1 – UI & integration |
| D'SILVA ORVIL RANJAN RANJANA | 2025AA05499 | Member 2 – NLU |
| HIMANSHU KUMAR | 2025AA05376 | Member 3 – Dialogue manager & rules |
| BOLLA MADHU BABU (Coordinator) | 2025AA05560 | Member 4 – Data layer & testing |

**Repository:** https://github.com/2025aa05560-madhu/conversational-ai-ncr-coordinator (tag `assignment-1`)
**Video:** [Microsoft Stream link – see STREAM_LINK.txt]

> Draft for the final report `report/Group_53_A1_PhaseI_Report.pdf`. The remaining *[brackets]*
> are the video details (Stream link and timestamps), filled in after recording.

---

## Abstract
Construction sites record defects as Non-Conformance Reports (NCRs), but NCRs are often closed
without proof that the defect was fixed and verified. We built a conversational assistant that
lets site engineers, QA/QC inspectors and project managers raise, update, query and close NCRs in
plain English. The assistant keeps context across turns, asks one clarifying question when
information is missing, and enforces the core rule that **an NCR can be closed only after its
corrective action is completed, evidence is attached and an inspector has approved it**. Every
backend action is reported with an explicit status (SUCCESS, BLOCKED, PENDING, FAILED or
SIMULATED), so the bot never claims an action succeeded when it did not. The Phase I prototype
uses Python, Streamlit, a rule-based NLU with an optional LLM fallback, and SQLite, and is
covered by 133 automated tests.

---

## D1. Problem definition and use cases

### Problem
On a construction project an inspector raises an NCR when work does not meet the drawings or
the standard, for example honeycombing in a column or insufficient rebar cover. The NCR should
be closed only after a corrective action has been carried out, proof (photos, test reports) has
been recorded, and an inspector has verified it. In practice NCRs are tracked in spreadsheets or
on paper, closure steps are skipped, and project managers cannot easily see which NCRs are open
or overdue. This creates quality, safety and audit risk.

### Target users
| User | Needs |
|---|---|
| Site engineer | Raise NCRs quickly from site, record corrective actions and evidence |
| QA/QC inspector | Review, approve or reject, and close NCRs with confidence that prerequisites are met |
| Project manager | See open and overdue NCRs by block, severity and age |

### Objectives
1. Let users manage the full NCR lifecycle through conversation, without forms.
2. Enforce closure prerequisites: completed corrective action, evidence, inspector approval.
3. Keep context across turns so users do not repeat NCR IDs.
4. Ask for missing information instead of guessing, one question at a time.
5. Report the real outcome of every action and recover gracefully from errors.

### Functional requirements
| # | Requirement |
|---|---|
| FR1 | Create an NCR with title, block/location and severity; ask for missing title or location |
| FR2 | Show an NCR with its actions, evidence, sign-off and what is still needed for closure |
| FR3 | List NCRs filtered by status, block, severity and age |
| FR4 | Add corrective actions and mark them completed |
| FR5 | Attach evidence references (photo, document, test report, note) |
| FR6 | Inspectors approve or reject; non-inspectors cannot |
| FR7 | Close only when all prerequisites are met; non-inspector requests go to pending approval |
| FR8 | Resolve "it" and follow-ups to the NCR currently being discussed |
| FR9 | Label every backend action SUCCESS / BLOCKED / PENDING / FAILED / SIMULATED |
| FR10 | Log every write and every conversation turn for audit and evidence |

### Non-functional requirements
Runs offline on BITS Prayogshala with only `streamlit` and `pytest`; deterministic behaviour for
testing; no real personal data; no secrets in the repository; a database or LLM failure never
crashes the app.

### Use cases
| # | Input | Expected behaviour | Output | Success criteria |
|---|---|---|---|---|
| UC1 | "I want to raise an NCR", then "Honeycombing on column C9, level 3, Block A, high severity" | Asks for the defect first; creates the NCR after the details arrive | CLARIFY, then SUCCESS with the new NCR ID | No NCR created from the vague request; created NCR has the right block, location and severity |
| UC2 | "show NCR-001" → "add corrective action: chip loose concrete and re-grout" → "mark it done" | Uses NCR-001 from the first turn for the later turns | INFO, SUCCESS, SUCCESS; status ACTION_COMPLETED | NCR ID is never asked again (multi-turn context) |
| UC3 | Inspector: "close NCR-003" (no evidence) | Refuses closure and lists what is missing | BLOCKED, mentions evidence | NCR-003 remains open |
| UC4 | Site engineer: "close NCR-004" | Work is complete but needs an inspector | PENDING; inspectors notified (SIMULATED) | NCR-004 not closed by a non-inspector; closes when the inspector asks |
| UC5 | "show open NCRs in Block B older than 7 days" | Queries the database with three filters | INFO list: NCR-005, NCR-007 | NCR-008 (2 days old) and closed NCRs excluded |

---

## D2. Architecture and design

### D2.1 Architecture
```
 User (browser)
      │  message + selected user/role
      ▼
┌─────────────────────────────┐
│ Streamlit UI  (src/app.py)   │  chat, status badges, action labels, NCR register,
│                              │  audit log, transcript logging / download
└──────────────┬──────────────┘
               │ DialogueManager.handle(text, user)
               ▼
┌─────────────────────────────┐      ┌──────────────────────────┐
│ NLU  (src/nlu/)              │─────▶│ Optional LLM fallback     │
│ intent rules + entity regex  │◀─────│ (src/llm_client.py)       │
└──────────────┬──────────────┘      └──────────────────────────┘
               │ intent, entities
               ▼
┌─────────────────────────────┐
│ Dialogue manager             │  DialogueState: current NCR, pending question,
│ (src/dialogue/)              │  last action, turns
│   + closure rules            │  evaluate_closure(facts, role) → BLOCKED / PENDING /
│     (src/rules/closure.py)   │  APPROVE_AND_CLOSE / CLOSE
└──────────────┬──────────────┘
               │ repository calls
               ▼
┌─────────────────────────────┐
│ NCRRepository                │  all SQL, typed errors, audit log
│ (src/db/repository.py)       │
│ SQLite data/ncr.db           │
└─────────────────────────────┘
```
📸 *[Insert a drawn version of this diagram.]*

### D2.2 Data flow for one turn
1. The UI sends the message and the selected user to `DialogueManager.handle()`.
2. The NLU classifies the intent with ordered rules and extracts entities. If no rule matches
   and an LLM is configured, the LLM chooses one of the same intent labels; it never writes data.
3. If a clarification is pending and the message answers it (or is a bare NCR ID), the pending
   request resumes with the merged details. Otherwise a new request starts.
4. Missing NCR IDs are filled from context (the current NCR). If something required is still
   missing, the bot asks one question and stores the request as pending (maximum two attempts).
5. For closure, the manager reads `get_closure_facts()` and applies `evaluate_closure()`.
6. Repository calls run in transactions; each is audited with its real outcome. Errors become a
   FAILED reply that says nothing was changed.
7. The reply, its overall status and the label of every backend action go back to the UI, which
   shows them and logs the turn to `evidence/transcripts/`.

### D2.3 Module interfaces
| Module | Interface |
|---|---|
| NLU | `parse(text, context=None, llm=None) -> NLUResult(intent, entities, confidence, source)` |
| LLM client | `get_llm_from_env() -> LLMIntentClassifier | None`; `classify(text, intents) -> str | None` |
| Dialogue | `DialogueManager(repo, llm=None).handle(text, user) -> Response(status, text, actions, data, intent)` |
| Rules | `evaluate_closure(facts, role) -> ClosureDecision(outcome, missing, reason)`; `can_transition(a, b)` |
| Data | `NCRRepository` methods (`create_ncr`, `list_ncrs`, `get_closure_facts`, …) returning dicts; errors `NotFoundError`, `ValidationError`, `RepositoryError` |
| Logging | `TranscriptLogger.log(turn)`, `transcript_markdown(turns)` |

Full detail: `docs/INTERFACE.md`.

### Technology decisions
| Component | Choice | Reason | Alternative considered |
|---|---|---|---|
| Language | Python 3.12 | Course requirement, available on Prayogshala | – |
| UI | Streamlit | Chat widgets and session state in pure Python; quick to demo | Flask + HTML (more code), Gradio |
| NLU | Ordered intent rules + regex entities | Offline, deterministic, explainable, fully unit-tested; domain vocabulary is small | LLM-only (non-deterministic, needs network/API key) |
| LLM | Optional OpenAI-compatible fallback | Handles unusual wording when available; works with hosted or local (Ollama) models | Fine-tuned classifier (no labelled data) |
| Dialogue | Custom slot-filling manager | Exact control of clarification, context and business rules | Rasa (heavy setup for Phase I) |
| Database | SQLite | No server, single file, standard library | PostgreSQL (planned if multi-user) |
| Tests | pytest | Readable, fixtures, JUnit output for evidence | unittest |

### D2.4 Data storage and dialogue-state persistence

#### Storage technology
The system stores all NCR data in a single **SQLite** database (`data/ncr.db`). SQLite was chosen
because it needs no server, is part of the Python standard library, keeps the whole data set in one
file that can be reset for demos, and is sufficient for a single-site prototype with one active user
at a time. All database access is isolated in one module, `src/db/repository.py`, so moving to
PostgreSQL in Phase II would change only the connection code.

#### Data model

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

#### Repository interface
Other modules never write SQL. They call `NCRRepository` methods, which return plain Python
dictionaries. The main methods are `create_ncr`, `get_ncr`, `list_ncrs` (filters: status, block,
severity, age, open only), `add_corrective_action`, `complete_corrective_action`, `add_evidence`,
`record_signoff` (rejected unless the user is an inspector), `get_closure_facts` and `log_event`.
The full contract is in `docs/INTERFACE.md`.

User-typed identifiers are normalised so the user does not need an exact format: `ncr 7`, `7` and
`NCR-007` all refer to `NCR-007`; `b` and `block b` both mean `Block B`.

#### Separation between data and business rules
The repository stores facts but does not decide whether an NCR may be closed.
`get_closure_facts(ncr_id)` returns what is still missing, for example:

```
{"ncr_id": "NCR-003", "status": "ACTION_COMPLETED",
 "evidence_count": 0, "latest_signoff": None,
 "missing": ["evidence", "inspector_signoff"]}
```

The rule engine uses this to return BLOCKED, PENDING or SUCCESS. Keeping the rule separate from
storage means each can be tested on its own.

#### Error handling and truthful status reporting
Every write runs inside a transaction. If it succeeds, an audit row with outcome `SUCCESS` is
written in the same transaction. If it fails, the transaction is rolled back (so nothing is
half-saved) and a separate audit row with outcome `FAILED` is written. Errors are raised as typed
exceptions: `NotFoundError` (e.g. NCR-999), `ValidationError` (e.g. unknown severity, non-inspector
sign-off) and `RepositoryError` (database unavailable or corrupt). The dialogue manager turns these
into a clear FAILED message instead of crashing, so the bot never reports a false success.

#### Dialogue-state persistence
Conversation context is held in a `DialogueState` object (`src/dialogue/state.py`), one per
browser session, stored in Streamlit's `st.session_state`. It records the current NCR (so "it"
and "mark it done" resolve without repeating the ID), the last corrective action, at most one
pending clarification (intent, slots collected so far, the slot asked for, and the number of
attempts) and the list of turns for transcripts. Context is per session and is cleared by
**New chat**; it is not written to the database. Persistent facts (NCRs, actions, evidence,
sign-offs, audit log) live in SQLite and survive restarts, verified by
`test_file_database_persists_between_connections`.

#### Synthetic demo data
`data/seed.py` loads 5 synthetic users and 8 NCRs. No real people, sites or projects are used.
Each NCR is set up to demonstrate a use case:

| NCR | State | Used for |
|---|---|---|
| NCR-001 | OPEN | UC2 – corrective action with multi-turn reference |
| NCR-002 | ACTION_PROPOSED | Completing an action |
| NCR-003 | Action done, **no evidence** | UC3 – closure must be BLOCKED |
| NCR-004 | Action + evidence, no sign-off | UC4 – PENDING approval |
| NCR-005 | Inspector REJECTED once | Rejected sign-off still blocks closure |
| NCR-006 | CLOSED | Fully closed example |
| NCR-007 | OPEN, Block B, 10 days old | UC5 – appears in "older than 7 days" |
| NCR-008 | OPEN, Block B, 2 days old | UC5 – must NOT appear |

---

## D3. Working implementation

### How to run (on BITS Prayogshala)
```bash
git clone https://github.com/2025aa05560-madhu/conversational-ai-ncr-coordinator.git
cd conversational-ai-ncr-coordinator
python3 -m pip install -r requirements.txt
python3 -m data.seed --reset                      # demo data
streamlit run src/app.py --server.port 8501 --server.address 0.0.0.0
```
Screenshots: `evidence/colab/02_setup_versions.jpg` (clone, install, versions) and
`evidence/colab/08_member1_streamlit_ui_blocked_pending_success.jpg` (the Streamlit app driven
through a blocked, a pending and a successful closure).

### What works
- **Chat UI:** user selector (site engineers, inspectors, project manager), example buttons,
  coloured status badge on every reply, and a label for each backend action. There are also
  tabs for the NCR register and the audit log.
- **Multi-turn state:** the current NCR is remembered, so "add corrective action: …", "mark it
  done" and "close it" work without the ID. Answering a clarification (even with a bare
  "NCR-001") resumes the original request.
- **Clarification:** a missing defect description, location, NCR ID, action text, evidence
  reference or approve/reject decision triggers one specific question. After two unhelpful
  answers the request is dropped, and "cancel" clears it.
- **Business rules:** closure is blocked until the work is complete. Non-inspectors get PENDING
  APPROVAL. An inspector closing a completed NCR records an approval, but an earlier rejection
  must be overturned explicitly. Closed NCRs accept no new actions or evidence.
- **Truthful status:** each backend action is SUCCESS, BLOCKED, PENDING, FAILED or SIMULATED.
  Inspector notifications and file upload are clearly SIMULATED.
- **Error handling:** unknown NCR IDs, unknown users, invalid values and database failures all
  return FAILED with "Nothing was changed". The app never crashes.
- **Transcripts:** every UI turn is appended to `evidence/transcripts/session_*.jsonl`, and the
  sidebar exports it as Markdown.

### Conversation transcripts
The five transcripts below are produced by `python3 scripts/generate_transcripts.py`, which
writes them to `evidence/transcripts/D3_transcripts.md` from fresh demo data.
Screenshots: `evidence/colab/06_member3_multi_turn_conversation.jpg` (multi-turn conversation
from raise to close) and `evidence/colab/08_member1_streamlit_ui_blocked_pending_success.jpg`.

**Transcript 1 – UC1, raise with clarification**
| User | Message | Status | Bot reply (shortened) |
|---|---|---|---|
| ravi.se | I want to raise an NCR | CLARIFY | What is the defect? Describe it briefly, with where it is… |
| ravi.se | Honeycombing on column C9, level 3, Block A, high severity | SUCCESS | Created NCR-009: Honeycombing on column C9 – Block A, Column C9, Level 3, severity high. Status: OPEN. |

**Transcript 2 – UC2, multi-turn context**
| User | Message | Status | Bot reply (shortened) |
|---|---|---|---|
| ravi.se | show NCR-001 | INFO | NCR-001 · OPEN · Block A, Level 2, Column C4 · high … Still needed: a corrective action, evidence, inspector sign-off. |
| ravi.se | add corrective action: chip loose concrete and re-grout | SUCCESS | Added corrective action #6 to NCR-001 … Status: ACTION_PROPOSED. |
| ravi.se | mark it done | SUCCESS | Marked action #6 on NCR-001 as done … Status: ACTION_COMPLETED. |
| ravi.se | attach photo c4_after_regrout.jpg | SUCCESS (+ upload SIMULATED) | Recorded photo … as evidence on NCR-001 … Still needed: inspector sign-off. |

**Transcript 3 – UC3, closure blocked**
| User | Message | Status | Bot reply (shortened) |
|---|---|---|---|
| meera.qc | close NCR-003 | BLOCKED | NCR-003 can't be closed yet. Missing: evidence …, inspector sign-off. |
| ravi.se | attach photo door_frame_plumb.jpg to NCR-003 | SUCCESS | Recorded photo … Still needed: inspector sign-off. |
| meera.qc | close NCR-003 | SUCCESS | NCR-003 is now CLOSED by meera.qc … |

**Transcript 4 – UC4, pending approval**
| User | Message | Status | Bot reply (shortened) |
|---|---|---|---|
| ravi.se | close NCR-004 | PENDING (+ notify SIMULATED) | …only an inspector can close it. NCR-004 is now PENDING APPROVAL. |
| ravi.se | approve NCR-004 | BLOCKED | Only an inspector can approve or reject an NCR… |
| meera.qc | close NCR-004 | SUCCESS | NCR-004 is now CLOSED by meera.qc … |

**Transcript 5 – UC5 query and error handling**
| User | Message | Status | Bot reply (shortened) |
|---|---|---|---|
| suresh.pm | show open NCRs in Block B older than 7 days | INFO | 2 open NCRs in Block B older than 7 days: NCR-005 …, NCR-007 … |
| suresh.pm | close NCR-999 | FAILED | NCR-999 does not exist. Nothing was changed. |
| suresh.pm | asdfgh qwerty | CLARIFY | Sorry, I didn't understand that. Could you rephrase? … |

---

## D4. Testing and limitations

### Test environment
> **Note:** BITS Prayogshala was not available when the remaining modules were completed (10 December 2026), so the full run of all four modules was carried out in **Google Colab**, using the same repository, notebook (`group53.ipynb`) and commands. The earlier data-layer run on 8 December 2026 was done on Prayogshala.

| Run | Environment | Scope | Result | Evidence |
|---|---|---|---|---|
| 8 Dec 2026 | **BITS Prayogshala** (JupyterLab, Linux 6.8, Python 3.12.3, pytest 9.2.0) | Data layer and demo data (conversation tests skipped – dialogue manager not yet merged) | 55 passed, 1 skipped | `evidence/01_prayogshala_…`–`05_prayogshala_…`, `evidence/test_results_prayogshala.md` |
| 10 Dec 2026 | Google Colab (Linux, Python 3.13.18, pytest 9.2.0, Streamlit 1.68.0), `group53.ipynb` → Run all | All four modules, Streamlit UI, full suite | **133 passed** | `evidence/colab/01_…`–`10_…` |

Commands:
```bash
python3 -m data.seed --reset
python3 -m pytest -v
python3 scripts/test_report.py      # writes evidence/test_results.md
```

### Summary
| Suite | File | Tests | Result (Colab, 10 Dec 2026) |
|---|---|---|---|
| Data layer | `tests/test_repository.py` | 50 | 50 passed |
| Demo data | `tests/test_seed.py` | 5 | 5 passed |
| NLU | `tests/test_nlu.py` | 38 | 38 passed |
| Closure rules | `tests/test_rules.py` | 20 | 20 passed |
| Dialogue manager | `tests/test_dialogue.py` | 12 | 12 passed |
| End-to-end scenarios | `tests/test_scenarios.py` | 8 | 8 passed |
| **Total** | | **133** | **133 passed** |

### Scenario tests
| ID | Scenario | Input | Expected | Actual | Pass |
|---|---|---|---|---|---|
| TS1 | Vague request → clarification (UC1) | "I want to raise an NCR", then the details | CLARIFY and no NCR created; then SUCCESS and one new NCR | CLARIFY asking for the defect; then SUCCESS, NCR-009 created | ✔ |
| TS2 | **Multi-turn context** (UC2) | "show NCR-001" → "add corrective action: … re-grout" → "mark it done" | Action saved on NCR-001 and completed; NCR ID not asked again | Both SUCCESS on NCR-001; reply never asks which NCR | ✔ |
| TS3 | Closure blocked (UC3) | Inspector: "close NCR-003" | BLOCKED, mentions evidence, NCR stays open | BLOCKED: "Missing: evidence …, inspector sign-off"; status unchanged | ✔ |
| TS4 | Non-inspector close (UC4) | Site engineer: "close NCR-004" | PENDING, NCR not closed | PENDING; status PENDING_APPROVAL; notification SIMULATED | ✔ |
| TS5 | Filtered query (UC5) | "show open NCRs in Block B older than 7 days" | NCR-007 listed, NCR-008 not | NCR-005 and NCR-007 listed; NCR-008 absent | ✔ |

### Negative and edge-case tests
| ID | Scenario | Input / condition | Expected | Actual | Pass |
|---|---|---|---|---|---|
| NEG1 | Invalid input | "close NCR-999" | FAILED naming NCR-999, no crash | FAILED: "NCR-999 does not exist. Nothing was changed." | ✔ |
| NEG2 | **Graceful failure** – database down | Connection closed, then "close NCR-004" | FAILED, never claims success | FAILED: "There is a problem with the database … Nothing was changed." | ✔ |
| NEG3 | Empty / nonsense input | "", "   ", "asdfgh qwerty" | CLARIFY, no crash | CLARIFY for all three | ✔ |

### Further tests of key behaviour
| Requirement | Test | Result |
|---|---|---|
| Full lifecycle raise → close, with role switch | `test_full_lifecycle_to_closure` | ✔ |
| Only inspectors approve | `test_only_inspector_can_approve`, `test_only_inspector_can_sign_off` | ✔ |
| Incomplete work cannot be approved | `test_cannot_approve_incomplete_work` | ✔ |
| Rejection must be overturned explicitly | `test_rejection_then_explicit_approval`, `test_inspector_must_overturn_rejection_explicitly` | ✔ |
| Bare ID answers an open question | `test_bare_id_answers_open_question` | ✔ |
| Clarification gives up after 2 tries | `test_clarification_gives_up_after_two_tries` | ✔ |
| Every action labelled | `test_every_backend_action_is_labelled` | ✔ |
| Failed writes logged FAILED, nothing saved | `test_failed_write_is_audited_as_failed_not_success` | ✔ |
| Corrupt database handled | `test_corrupt_database_file_raises_repository_error` | ✔ |
| LLM used only when rules fail; bad LLM answers ignored | `test_llm_only_used_when_rules_fail`, `test_bad_llm_answer_is_ignored` | ✔ |

Screenshots: `evidence/colab/09_d4_scenario_tests_8_passed.jpg` (TS1–TS5, NEG1–NEG3) and
`evidence/colab/10_full_suite_133_passed.jpg`; earlier Prayogshala run:
`evidence/03_prayogshala_pytest_part2_summary.png`.

### Reproducibility
| Item | Value |
|---|---|
| Python / pytest | 3.12.3 / 9.2.0 (Prayogshala, 8 Dec); 3.13.18 / 9.2.0 (Colab, 10 Dec) |
| Streamlit | 1.68.0 (Colab, 10 Dec) |
| NLU | Rule-based; no model needed. Optional LLM fallback not used in these runs (`LLM_API_KEY` not set) |
| Quantization | Not applicable (no local model used) |
| Data | Synthetic seed data (`data/seed.py`); tests use a fixed clock (1 Dec 2026 09:00 UTC) |
| Measurement | Pass/fail of automated tests; transcripts generated from fresh seed data |

### Limitations
1. **Rule-based NLU coverage.** It understands the phrasings it was written for, in English.
   Unusual wording gets a clarification request rather than a guess. The LLM fallback helps only
   if it is configured.
2. **Single-site, single-user prototype.** SQLite handles one writer at a time.
3. **No real authentication.** The user picks a synthetic identity, and roles are trusted.
4. **Evidence is a reference only.** File names or links are stored, but files are not uploaded
   or analysed. This is shown as SIMULATED.
5. **Notifications are simulated.** No email or message reaches inspectors.
6. **One pending question at a time.** A new request replaces an unanswered one.
7. **Inspector "close" implies approval** on a completed NCR. Some sites may require a separate
   approval step.
8. **Synthetic data only.** Standards references are illustrative.

---

## Planned Phase II extension
- **Photo-assisted inspection:** analyse uploaded evidence photos, for example to confirm that the
  defect area was repaired, and attach the result to the NCR.
- **Standards retrieval with citations:** retrieve relevant clauses (for example from IS 456)
  when an NCR is raised or closed, and cite the source passage in the reply.
- **Approval workflow:** multi-level approvals (inspector → project manager for critical NCRs),
  real notifications and authenticated users.

---

## D5. Individual contributions
| Member | Registration No. | Technical contribution | Video timestamp | Demonstrated component | Repository evidence |
|---|---|---|---|---|---|
| GARUD NILESH PRALHAD | 2025AA05754 | UI & integration | [mm:ss–mm:ss] | Streamlit app, transcripts | `src/app.py`, `src/logging_utils.py`, `scripts/generate_transcripts.py` |
| D'SILVA ORVIL RANJAN RANJANA | 2025AA05499 | NLU | [mm:ss–mm:ss] | Intent/entity output, NLU tests | `src/nlu/`, `src/llm_client.py`, `tests/test_nlu.py` |
| HIMANSHU KUMAR | 2025AA05376 | Dialogue manager & rules | [mm:ss–mm:ss] | Multi-turn demo, blocked/pending closure | `src/dialogue/`, `src/rules/`, `tests/test_rules.py`, `tests/test_dialogue.py` |
| BOLLA MADHU BABU | 2025AA05560 | Data layer & testing | [mm:ss–mm:ss] | Seed data, test suite, test report | `src/db/`, `data/seed.py`, `tests/`, `scripts/test_report.py` |

Per-member challenges and own work: see `CONTRIBUTIONS.md`.

---

## Disclosure of AI assistance
The first version of all code, tests, scripts and documentation in the repository was generated
with Claude (Anthropic), which also helped with Git and Prayogshala setup. *[Each member: state
what you reviewed, changed, tested and can explain, and which other tools, if any, you used.]*

## Execution evidence (screenshots)
| Environment | Files | Shows |
|---|---|---|
| BITS Prayogshala, 8 Dec 2026 | `evidence/01_prayogshala_seed_data.png` | Demo data seeded |
| | `evidence/02_prayogshala_pytest_part1.png`, `03_prayogshala_pytest_part2_summary.png` | Data-layer tests: 55 passed, 1 skipped |
| | `evidence/04_prayogshala_test_report_part1.png`, `05_prayogshala_test_report_part2.png` | Generated test report |
| Google Colab, 10 Dec 2026 (`group53.ipynb`) | `evidence/colab/01_notebook_header_team.jpg`, `02_setup_versions.jpg` | Team, setup and versions |
| | `evidence/colab/03_member4_data_layer_55_passed.jpg` | Member 4 – data layer |
| | `evidence/colab/04_member2_nlu_38_passed.jpg` | Member 2 – NLU |
| | `evidence/colab/05_…`, `06_…`, `07_member3_dialogue_32_passed.jpg` | Member 3 – rules and dialogue |
| | `evidence/colab/08_member1_streamlit_ui_blocked_pending_success.jpg` | Member 1 – Streamlit UI |
| | `evidence/colab/09_d4_scenario_tests_8_passed.jpg`, `10_full_suite_133_passed.jpg` | D4 scenarios and full suite (133 passed) |
