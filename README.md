# Construction Inspection NCR Closure Coordinator

**Group 53 · Conversational AI (S1-26_AIMLCZG521) · Assignment 1 – Phase I**
BITS Pilani WILP · M.Tech AIML

A conversational assistant that helps site engineers, QA/QC inspectors and project managers
raise, track and close **Non-Conformance Reports (NCRs)** on a construction site. Its core rule:
**an NCR cannot be closed until a corrective action is completed, evidence is attached and an
inspector has signed off.** The bot never reports an action as done unless it actually succeeded.

> **Status:** ✅ Phase I prototype working end to end – Streamlit chat UI, NLU, dialogue manager
> with closure rules, SQLite data layer and 133 passing tests.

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
| NLU | Rule-based intents + regex entities, optional LLM fallback | Works offline and deterministically on Prayogshala; every rule is unit-tested. An OpenAI-compatible LLM (OpenAI, Ollama, …) is used only for messages the rules can't classify, and only if `LLM_API_KEY` is set |
| Testing | pytest | Standard, readable, produces JUnit XML for evidence |

---

## Repository structure

```
.
├── src/
│   ├── db/
│   │   ├── schema.sql          # database schema
│   │   └── repository.py       # data access layer (NCRRepository)
│   ├── nlu/
│   │   ├── intent.py           # intent classification (rules + optional LLM)
│   │   └── entities.py         # NCR id, block, location, severity, age, evidence …
│   ├── llm_client.py           # optional OpenAI-compatible LLM fallback
│   ├── dialogue/
│   │   ├── state.py            # per-session context (current NCR, pending question)
│   │   └── manager.py          # DialogueManager.handle() – the conversation logic
│   ├── rules/closure.py        # closure business rules + allowed status moves
│   ├── logging_utils.py        # transcript logging / Markdown export
│   └── app.py                  # Streamlit chat UI
├── data/seed.py                # synthetic demo data
├── tests/                      # pytest suite (133 tests)
├── scripts/
│   ├── test_report.py          # writes evidence/test_results.md
│   └── generate_transcripts.py # writes evidence/transcripts/D3_transcripts.md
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
- *Optional:* an LLM API key (or a local Ollama model) for the NLU fallback – the bot works
  without one. Put it in `.env`, never commit it.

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

**2. Start the chatbot**
```bash
streamlit run src/app.py
```
Open the URL it prints (default http://localhost:8501). On Prayogshala or another remote
machine use `streamlit run src/app.py --server.port 8501 --server.address 0.0.0.0` and open the
port through the lab's proxy. The app creates and seeds `data/ncr.db` automatically if it does
not exist.

In the app: pick a user in the sidebar (switch between site engineer and inspector to see the
approval rules), chat in the **Chat** tab, and check the **NCR register** and **Audit log** tabs.
Every turn is saved to `evidence/transcripts/session_*.jsonl`; **Download transcript** exports it
as Markdown.

**3. Generate the five D3 transcripts without the UI**
```bash
python3 scripts/generate_transcripts.py      # -> evidence/transcripts/D3_transcripts.md
```

**Demo users** (all synthetic): `ravi.se`, `anita.se` (site engineers), `meera.qc`, `john.qc`
(inspectors), `suresh.pm` (project manager).

---

## Expected input and output

| Input | Status | Example response |
|---|---|---|
| `I want to raise an NCR` | CLARIFY | "Sure. What is the defect? Describe it briefly, with where it is…" |
| `show NCR-001` → `add corrective action: re-grout` → `mark it done` | SUCCESS | Action added to and completed on NCR-001 without asking for the ID again |
| `close NCR-003` | BLOCKED | "NCR-003 can't be closed yet. Missing: evidence (…), inspector sign-off." |
| `close NCR-004` (as site engineer) | PENDING | "…only an inspector can close it. NCR-004 is now PENDING APPROVAL. Inspectors were notified (simulated…)" |
| `close NCR-004` (as inspector) | SUCCESS | "NCR-004 is now CLOSED by meera.qc…" |
| `show open NCRs in Block B older than 7 days` | INFO | List with NCR-005 and NCR-007 (not NCR-008) |
| `close NCR-999` | FAILED | "NCR-999 does not exist. Nothing was changed." |
| `asdfgh qwerty` | CLARIFY | "Sorry, I didn't understand that. Could you rephrase?…" |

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
| `tests/test_nlu.py` | Intent classification (22 phrasings), entity extraction, LLM fallback behaviour |
| `tests/test_rules.py` | Closure rules for every role and missing-item combination, status transitions |
| `tests/test_dialogue.py` | Full lifecycle to closure, clarification limits, cancel, role checks, action labels |
| `tests/test_scenarios.py` | 5 scenario + 3 negative end-to-end chatbot tests (TS1–TS5, NEG1–NEG3) |

Current result: **133 passed**.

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
- English-only input; the rule-based NLU understands the phrasings it was written for. Unusual
  wording gets a clarification request (or the optional LLM fallback) rather than a guess.
- One clarifying question is pending at a time; after two unhelpful answers the request is dropped.
- An inspector saying "close" on a fully worked NCR counts as their approval.
- Status changes are not restricted to a fixed transition order at the database level
  (enforced by the rule engine instead).
- Notifications to inspectors are simulated; no email or message is sent.

---

## Phase II extension

- Photo-assisted inspection (image evidence analysis)
- Retrieval over construction standards (e.g. IS 456) with **cited** passages
- Multi-step approval workflow with role-based permissions

---

## Team ownership

| Member | Registration No. | Module | Key files |
|---|---|---|---|
| Member 1 – GARUD NILESH PRALHAD | 2025AA05754 | UI & integration | `src/app.py`, `src/logging_utils.py`, `scripts/generate_transcripts.py` |
| Member 2 – D'SILVA ORVIL RANJAN RANJANA | 2025AA05499 | NLU | `src/nlu/`, `src/llm_client.py` |
| Member 3 – HIMANSHU KUMAR | 2025AA05376 | Dialogue manager & rules | `src/dialogue/`, `src/rules/` |
| Member 4 – BOLLA MADHU BABU (Coordinator) | 2025AA05560 | Data layer & testing | `src/db/`, `data/seed.py`, `tests/`, `scripts/` |

Details, commits and challenges per member: [`CONTRIBUTIONS.md`](CONTRIBUTIONS.md).

---

## AI assistance disclosure

AI tools were used during development. The first version of every module in this repository
(data layer, NLU, dialogue manager and rules, Streamlit UI, tests, scripts and documentation)
was generated with Claude (Anthropic) and committed from the `2025aa05560-madhu` account. Each
member records in `CONTRIBUTIONS.md` what they reviewed, changed, tested and demonstrated
themselves.

---

## Submission links

- Report: `report/Group_53_A1_PhaseI_Report.pdf`
- Video (Microsoft Stream): see `STREAM_LINK.txt`
- Phase I snapshot: git tag `assignment-1`
