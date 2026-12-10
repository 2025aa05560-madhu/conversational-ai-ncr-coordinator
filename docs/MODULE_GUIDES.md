# Module guides – Members 1 to 3

What each member should read, run, and show in their ~4-minute video segment, plus questions
to be ready for in a viva. Member 4's guide is `docs/MEMBER4_DATA_AND_TESTING.md`.

The brief marks each member on their own module, commits and video segment. Before recording,
read your files line by line, run them on Prayogshala, and make at least one improvement of your
own, committed from **your own GitHub account**. Record that work in `CONTRIBUTIONS.md`.

---

## Member 1 – UI & integration

**Files:** `src/app.py`, `src/logging_utils.py`, `scripts/generate_transcripts.py`

**Key ideas to explain**
- `st.cache_resource` keeps one database connection for the app; `st.session_state` keeps one
  `DialogueManager` (and its context) per browser session.
- Streamlit reruns the script on every interaction; new messages are appended to
  `st.session_state.messages` and `st.rerun()` redraws the chat.
- Every reply shows its overall status badge and each backend action's own label.
- Each turn is appended to `evidence/transcripts/session_*.jsonl`; **Download transcript**
  exports Markdown.
- `streamlit run src/app.py` only adds `src/` to the import path, so `app.py` adds the repo root.

**Video demo (≈4 min)**
1. Show your files and commits on GitHub.
2. Start the app on Prayogshala: `streamlit run src/app.py --server.port 8501 --server.address 0.0.0.0`.
3. As `Ravi Kumar`: raise an NCR with a vague request, then answer the question.
4. Switch to `Meera Iyer (inspector)` and close an NCR; show the NCR register and audit log tabs.
5. Download the transcript; run `python3 scripts/generate_transcripts.py`.
6. One challenge you faced and how you solved it.

**Viva questions:** Why cache the repository but not the dialogue manager? What happens to
context on "New chat"? How would you add login?

---

## Member 2 – NLU

**Files:** `src/nlu/intent.py`, `src/nlu/entities.py`, `src/llm_client.py`, `tests/test_nlu.py`

**Key ideas to explain**
- `classify_rules()` checks intents in a fixed order. Order matters: a plural "NCRs" without an
  ID is a list query even if it contains "closed"; "close" is checked before evidence words.
- `entities.py` uses regular expressions for NCR ID ("ncr 7" → NCR-007), block, location,
  severity synonyms ("major" → high), age ("2 weeks" → 14 days), status filters, evidence files,
  decisions and action text.
- `extract_title()` removes filler words to decide whether a message actually describes a defect;
  `is_meaningful()` rejects answers like "hmm".
- The LLM is a fallback only: called when rules return `unknown`, limited to the same intent
  labels, any other answer or error is ignored, and it never writes data.

**Video demo (≈4 min)**
1. Show your files and commits.
2. In a notebook cell or Python shell:
   ```python
   from src.nlu import parse
   for t in ["I want to raise an NCR", "show open NCRs in Block B older than 7 days",
             "reject NCR-5 because cracks still visible", "asdfgh"]:
       print(t, "->", parse(t).as_dict())
   ```
3. Run `python3 -m pytest -v tests/test_nlu.py`.
4. Optional: set `LLM_API_KEY` (or an Ollama `LLM_BASE_URL`) and show a message only the LLM classifies.
5. One challenge and how you solved it.

**Viva questions:** Why rules first instead of an LLM? Give a message your rules misclassify and
how you'd fix it. How do you stop the LLM from inventing an intent?

---

## Member 3 – Dialogue manager & rules

**Files:** `src/dialogue/state.py`, `src/dialogue/manager.py`, `src/rules/closure.py`,
`tests/test_rules.py`, `tests/test_dialogue.py`

**Key ideas to explain**
- `DialogueState.current_ncr` gives multi-turn context: "mark it done" uses the NCR from earlier.
- One pending clarification (`PendingRequest`) at a time; the next message resumes it if it
  answers the question; after two failed attempts the request is dropped; "cancel" clears it.
- `evaluate_closure(facts, role)` is a pure function: BLOCKED if work is missing, PENDING for
  non-inspectors, APPROVE_AND_CLOSE for an inspector on finished work, explicit approval needed
  after a rejection.
- Every backend action returns its own label; repository exceptions become FAILED with
  "Nothing was changed".

**Video demo (≈4 min)**
1. Show your files and commits.
2. In the app or with `python3 scripts/generate_transcripts.py`: show NCR-001 → add action →
   "mark it done" (context), then "close NCR-003" (BLOCKED) and "close NCR-004" as a site
   engineer (PENDING) and as an inspector (SUCCESS).
3. Run `python3 -m pytest -v tests/test_rules.py tests/test_dialogue.py tests/test_scenarios.py`.
4. One challenge and how you solved it.

**Viva questions:** Why keep the closure rule separate from the database? What happens if the
database fails halfway through a close? Why does an inspector's "close" count as approval, and
when wouldn't you want that?
