"""Run the five D3 use-case conversations and save them as transcripts.

    python3 scripts/generate_transcripts.py
    -> evidence/transcripts/D3_transcripts.md

Each conversation runs against a fresh copy of the synthetic demo data, so
the output is the same every time. Run it on Prayogshala and screenshot the
output for the report. Live transcripts from the Streamlit UI are saved
separately in evidence/transcripts/session_*.jsonl.
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from data.seed import seed  # noqa: E402
from src.db.repository import NCRRepository  # noqa: E402
from src.dialogue import DialogueManager  # noqa: E402
from src.logging_utils import transcript_markdown  # noqa: E402

CONVERSATIONS = [
    ("UC1 – Raise an NCR with clarification", [
        ("ravi.se", "I want to raise an NCR"),
        ("ravi.se", "Honeycombing on column C9, level 3, Block A, high severity"),
    ]),
    ("UC2 – Multi-turn corrective action (context carried across turns)", [
        ("ravi.se", "show NCR-001"),
        ("ravi.se", "add corrective action: chip loose concrete and re-grout"),
        ("ravi.se", "mark it done"),
        ("ravi.se", "attach photo c4_after_regrout.jpg"),
    ]),
    ("UC3 – Closure blocked because evidence is missing", [
        ("meera.qc", "close NCR-003"),
        ("ravi.se", "attach photo door_frame_plumb.jpg to NCR-003"),
        ("meera.qc", "close NCR-003"),
    ]),
    ("UC4 – Non-inspector close goes to pending approval", [
        ("ravi.se", "close NCR-004"),
        ("ravi.se", "approve NCR-004"),
        ("meera.qc", "close NCR-004"),
    ]),
    ("UC5 – Filtered query, plus error handling", [
        ("suresh.pm", "show open NCRs in Block B older than 7 days"),
        ("suresh.pm", "close NCR-999"),
        ("suresh.pm", "asdfgh qwerty"),
    ]),
]


def main() -> None:
    out_dir = ROOT / "evidence" / "transcripts"
    out_dir.mkdir(parents=True, exist_ok=True)
    parts = []
    for title, turns in CONVERSATIONS:
        repo = NCRRepository(":memory:")
        repo.init_schema()
        seed(repo)
        dm = DialogueManager(repo)
        for user, text in turns:
            resp = dm.handle(text, user=user)
            print(f"[{user}] {text}\n  -> {resp.status}: {resp.text.splitlines()[0]}")
        print()
        parts.append(transcript_markdown(dm.state.turns, title=title,
                                         notes="Fresh synthetic demo data; rule-based NLU"))
        repo.close()
    path = out_dir / "D3_transcripts.md"
    path.write_text("\n".join(parts), encoding="utf-8")
    print(f"Wrote {path.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
