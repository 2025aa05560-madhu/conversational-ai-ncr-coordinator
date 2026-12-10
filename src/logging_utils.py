"""Transcript logging (Member 1 – UI & integration).

Every chat turn is appended to ``evidence/transcripts/<session>.jsonl`` so
conversations can be reproduced for D3, and can be exported as Markdown
for the report.
"""

from __future__ import annotations

import json
import platform
from datetime import datetime
from pathlib import Path

TRANSCRIPT_DIR = Path("evidence/transcripts")


class TranscriptLogger:
    def __init__(self, session_name: str | None = None, folder: Path | str = TRANSCRIPT_DIR):
        self.folder = Path(folder)
        self.session = session_name or datetime.now().strftime("session_%Y%m%d_%H%M%S")
        self.path = self.folder / f"{self.session}.jsonl"

    def log(self, turn: dict) -> None:
        """Append one turn. Logging problems never break the chat."""
        try:
            self.folder.mkdir(parents=True, exist_ok=True)
            with self.path.open("a", encoding="utf-8") as fh:
                fh.write(json.dumps(turn, ensure_ascii=False) + "\n")
        except OSError:
            pass


def transcript_markdown(turns: list, title: str = "Conversation transcript", notes: str = "") -> str:
    lines = [
        f"# {title}",
        "",
        f"- Generated: {datetime.now().isoformat(timespec='seconds')}",
        f"- Machine: {platform.node()} ({platform.system()} {platform.release()}), "
        f"Python {platform.python_version()}",
    ]
    if notes:
        lines.append(f"- {notes}")
    lines += ["", "| # | User | Message | Bot status | Bot reply | Actions |", "|---|---|---|---|---|---|"]
    for i, t in enumerate(turns, 1):
        actions = "<br>".join(f"{d} – **{s}**" for d, s in t.get("actions", [])) or "–"
        reply = (t.get("reply") or "").replace("\n", "<br>").replace("|", "\\|")
        msg = (t.get("input") or "*(empty)*").replace("|", "\\|")
        lines.append(f"| {i} | {t.get('user')} | {msg} | **{t.get('status')}** | {reply} | {actions} |")
    return "\n".join(lines) + "\n"
