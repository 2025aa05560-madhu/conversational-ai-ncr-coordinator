# Construction Inspection NCR Closure Coordinator

**Group 53 · Conversational AI (S1-26_AIMLCZG521) · Assignment 1 – Phase I**
BITS Pilani WILP · M.Tech AIML

A conversational assistant that helps site engineers, QA/QC inspectors and project managers
raise, track and close **Non-Conformance Reports (NCRs)** on a construction site. Its core rule:
**an NCR cannot be closed until a corrective action is completed, evidence is attached and an
inspector has signed off.** The bot never reports an action as done unless it actually succeeded.

> **Status:** 🚧 Phase I in progress. ✅ Data layer & tests (Member 4) are complete.
> NLU, dialogue manager and Streamlit UI are being built – see [Team ownership](#team-ownership).

---

## Contents
1. [Problem and target users](#problem-and-target-users)
2. [Use cases](#use-cases)
3. [Architecture](#architecture)
4. [Repository structure](#repository-structure)
5. [Prerequisites](#prerequisites)
6. [Setup and installation](#setup-and-installation)
7. [Running the project](#running-the-project)
8. [Expected input and output](#expected-input-and-output)
9. [Tests](#tests)
10. [Action status labels](#action-status-labels)
11. [Limitations](#limitations)
12. [Phase II extension](#phase-ii-extension)
13. [Team ownership](#team-ownership)
14. [AI assistance disclosure](#ai-assistance-disclosure)
15. [Submission links](#submission-links)

---

## Problem and target users

On construction sites, defects such as honeycombing, insufficient rebar cover or wrong materials
are recorded as NCRs. NCRs are often closed on paper or in spreadsheets **without proof that the
fix was made or verified**, which creates quality and safety risk.

| Target user | What they do with the bot |
|---|---|
| Site engineer | Raise NCRs, propose and complete corrective actions, attach evidence |
| QA/QC inspector | Review, approve or reject, and close NCRs |
| Project manager | Query open / overdue NCRs by block, severity or age |

**NCR lifecycle**

```
OPEN → ACTION_PROPOSED → ACTION_COMPLETED → PENDING_APPROVAL → CLOSED
```
Closure requires: ✔ corrective action completed · ✔ at least one piece of evidence · ✔ latest inspector sign-off = APPROVED

---

## Use cases

| # | Example user input | Expected behaviour | Success criterion |
|---|---|---|---|
| UC1 | "I want to raise an NCR" | Asks for missing details (defect, location, severity) before creating | No NCR is created with invented data |
| UC2 | "Show NCR-001" → "add corrective action: re-grout" → "mark it done" | Remembers which NCR "it" refers to | ID is not asked again (multi-turn context) |
| UC3 | "Close NCR-003" (no evidence) | **BLOCKED**, lists what is missing | NCR stays open |
| UC4 | Site engineer: "Close NCR-004" | **PENDING APPROVAL** – needs an inspector | NCR not closed by a non-inspector |
| UC5 | "Show open NCRs in Block B older than 7 days" | Filtered list from the database | Only matching NCRs returned |
| NEG | "Close NCR-999" / database unavailable | **FAILED** with a clear message | No crash, no false success |

---

## Architecture

```
┌──────────────────────┐
│  Streamlit chat UI   │  role selector, chat, status badges         (Member 1)
└──────────┬───────────┘
           ▼
┌──────────────────────┐
│ NLU                  │  intent + entities (NCR id, block, severity) (Member 2)
│ LLM + rule fallback  │
└──────────┬───────────┘
           ▼
┌──────────────────────┐
│ Dialogue manager     │  session state, clarification, references   (Member 3)
│ + closure rule engine│  decides SUCCESS / BLOCKED / PENDING / FAILED
└──────────┬───────────┘
           ▼
┌──────────────────────┐
│ NCRRepository        │  all SQL, typed errors, audit log            (Member 4)
│ SQLite (data/ncr.db) │  get_closure_facts() → rule engine
└──────────────────────┘
```

**Data model** (`src/db/schema.sql`): `users`, `ncr`, `corrective_action`, `evidence`,
`signoff`, `audit_log`. Every write is recorded in `audit_log` with its real outcome.

Module contracts are documented in [`docs/INTERFACE.md`](docs/INTERFACE.md).

### Technology choices

| Component | Choice | Reason |
|---|---|---|
| Language | Python 3.10+ | Course requirement; rich NLP ecosystem |
| UI | Streamlit | Chat UI in pure Python, quick to demo |
| Database | SQLite | Zero setup, single file, enough for a single-site prototype |
| NLU | LLM with rule-based fallback | *To be finalised by Member 2* |
| Testing | pytest | Standard, readable, produces JUnit XML for evidence |

---

## Repository structure

```
.
├── src/
│   ├── db/
│   │   ├── schema.sql          # database schema
│   │   └── repository.py       # data access layer (NCRRepository)
│   ├── nlu/                    # (Member 2) intent + entity extraction
│   ├── dialogue/               # (Member 3) state + dialogue manager
│   ├── rules/                  # (Member 3) closure rules
│   └── app.py                  # (Member 1) Streamlit entry point
├── data/seed.py                # synthetic demo data
├── tests/                      # pytest suite
├── scripts/test_report.py      # writes evidence/test_results.md
├── docs/                       # interface + module docs
├── evidence/                   # screenshots, transcripts, test results
├── report/                     # final PDF report
├── requirements.txt
├── .env.example
├── CONTRIBUTIONS.md
└── STREAM_LINK.txt
```

---

## Prerequisites

- Python **3.10 or newer** (`python3 --version`)
- Git
- Development and testing on **BITS Prayogshala** (screenshots go in `evidence/`)
- LLM API key – *only once the NLU module is added*; never commit it

---

## Setup and installation

```bash
git clone https://github.com/2025aa05560-madhu/conversational-ai-ncr-coordinator.git
cd conversational-ai-ncr-coordinator

python3 -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate

python3 -m pip install -r requirements.txt
cp .env.example .env               # then fill in values locally
```

---

## Running the project

**1. Create the database with demo data**
```bash
python3 -m data.seed --reset
```
Output:
```
Seeded 5 users and 8 NCRs into data/ncr.db
  NCR-001  OPEN              Block A  Honeycombing on column face
  NCR-002  ACTION_PROPOSED   Block A  Insufficient rebar cover in slab
  NCR-003  ACTION_COMPLETED  Block C  Misaligned door frame
  NCR-004  ACTION_COMPLETED  Block C  Waterproofing membrane lap too short
  NCR-005  PENDING_APPROVAL  Block B  Cube test below target strength
  NCR-006  CLOSED            Block A  Wrong grade of tiles laid
  NCR-007  OPEN              Block B  Cracks in plaster
  NCR-008  OPEN              Block B  Missing fire-stop sealant
```

**2. Start the chatbot** *(available once Member 1's UI is merged)*
```bash
streamlit run src/app.py
```

**Demo users** (all synthetic): `ravi.se`, `anita.se` (site engineers), `meera.qc`, `john.qc`
(inspectors), `suresh.pm` (project manager).

---

## Expected input and output

| Input | Status | Example response |
|---|---|---|
| `close NCR-003` | BLOCKED | "NCR-003 can't be closed yet. Missing: evidence, inspector sign-off." |
| `close NCR-004` (as site engineer) | PENDING | "NCR-004 is ready. Sent to an inspector for approval." |
| `show open NCRs in Block B older than 7 days` | INFO | List with NCR-005 and NCR-007 |
| `close NCR-999` | FAILED | "NCR-999 does not exist." |

---

## Tests

```bash
pytest -v                          # run everything
python3 scripts/test_report.py     # also writes evidence/test_results.md
```

| File | What it covers |
|---|---|
| `tests/test_repository.py` | Schema, CRUD, filters, closure facts, audit logging, DB failure handling |
| `tests/test_seed.py` | Demo data supports every use case |
| `tests/test_scenarios.py` | 5 scenario + 3 negative end-to-end chatbot tests (TS1–TS5, NEG1–NEG3) |

Current result: **55 passed, 1 skipped**. `test_scenarios.py` is skipped automatically until
the dialogue manager (`src/dialogue/manager.py`) is merged; it then runs with no changes.

---

## Action status labels

Every action the bot reports carries exactly one label:

| Label | Meaning |
|---|---|
| ✅ SUCCESS | Written to the database |
| ⛔ BLOCKED | Refused by a business rule (e.g. missing evidence) |
| ⏳ PENDING | Waiting for inspector approval |
| ❌ FAILED | Error – invalid input, missing record or database problem |
| 🧪 SIMULATED | Demo-only action, nothing persisted |

Failures are logged in `audit_log` as `FAILED`, never as success.

---

## Limitations

- Single-site prototype on SQLite; no concurrent multi-user writes.
- No real login: the user is chosen from a list of synthetic demo users.
- Evidence is stored as a file name / reference; files are not uploaded or checked.
- English-only input.
- Status changes are not yet restricted to a fixed transition order at the database level
  (enforced by the rule engine instead).
- *Further limitations to be added after integration testing.*

---

## Phase II extension

- Photo-assisted inspection (image evidence analysis)
- Retrieval over construction standards (e.g. IS 456) with **cited** passages
- Multi-step approval workflow with role-based permissions

---

## Team ownership

| Member | Registration No. | Module | Key files |
|---|---|---|---|
| Member 1 – *[Name]* (Coordinator) | *[Reg]* | UI & integration | `src/app.py`, `src/ui/` |
| Member 2 – *[Name]* | *[Reg]* | NLU | `src/nlu/`, `src/llm_client.py` |
| Member 3 – *[Name]* | *[Reg]* | Dialogue manager & rules | `src/dialogue/`, `src/rules/` |
| Member 4 – *[Name]* | 2025AA05560 | Data layer & testing | `src/db/`, `data/seed.py`, `tests/`, `scripts/` |

Details, commits and challenges per member: [`CONTRIBUTIONS.md`](CONTRIBUTIONS.md).

---

## AI assistance disclosure

AI tools were used during development, as permitted by the course. Each member lists the
tools, how they were used and which parts were generated in `CONTRIBUTIONS.md`. All code has
been reviewed, run and tested by its credited author, who can explain it.

---

## Submission links

- Report: `report/Group_53_A1_PhaseI_Report.pdf`
- Video (Microsoft Stream): see `STREAM_LINK.txt`
- Phase I snapshot: git tag `assignment-1`
