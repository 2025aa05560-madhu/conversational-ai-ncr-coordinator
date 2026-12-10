"""Intent classification (Member 2 – NLU).

Rule-based first: fast, offline, deterministic and easy to test. If the
rules cannot decide (intent ``unknown``) and an LLM is configured, the
LLM is asked to pick one of the same intents. The LLM is never required.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

from src.nlu import entities as ent

INTENTS = (
    "greet_help", "cancel", "raise_ncr", "show_ncr", "list_ncrs", "add_action",
    "complete_action", "add_evidence", "signoff", "close_ncr", "unknown",
)

INTENT_DESCRIPTIONS = {
    "greet_help": "greeting or asking what the bot can do",
    "cancel": "stop or cancel the current request",
    "raise_ncr": "create / raise / log a new non-conformance report",
    "show_ncr": "show the details or status of one specific NCR",
    "list_ncrs": "list or search several NCRs (by block, status, severity, age)",
    "add_action": "propose or add a corrective action to an NCR",
    "complete_action": "mark a corrective action as done / completed",
    "add_evidence": "attach evidence (photo, document, test report, note) to an NCR",
    "signoff": "inspector approves or rejects an NCR",
    "close_ncr": "close an NCR",
    "unknown": "none of the above",
}


@dataclass
class NLUResult:
    intent: str
    entities: dict = field(default_factory=dict)
    confidence: float = 1.0
    source: str = "rules"  # "rules" | "llm" | "none"

    def as_dict(self) -> dict:
        return {"intent": self.intent, "entities": self.entities,
                "confidence": self.confidence, "source": self.source}


def _has(pattern: str, text: str) -> bool:
    return re.search(pattern, text, re.IGNORECASE) is not None


def classify_rules(text: str) -> tuple[str, float]:
    t = (text or "").strip().lower()
    if not t:
        return "unknown", 0.0
    has_id = ent.extract_ncr_id(t) is not None
    plural = _has(r"\bncrs\b|\breports\b|\bnon[\s\-]?conformances\b", t)

    if _has(r"^(cancel|stop|never\s*mind|forget\s+it|abort)\b", t):
        return "cancel", 0.95
    if _has(r"^(hi|hello|hey|good\s+(morning|afternoon|evening))\b|\bhelp\b|what\s+can\s+you\s+do", t) \
            and not has_id and len(t.split()) <= 6:
        return "greet_help", 0.9
    # A listing question mentions several NCRs and no single id.
    if plural and not has_id and not _has(r"\b(raise|create|log)\b", t):
        return "list_ncrs", 0.9
    if _has(r"\b(list|which|how\s+many)\b.*\bncr", t) and not has_id:
        return "list_ncrs", 0.85
    if _has(r"\bclose\b|\bclosure\b", t) and not _has(r"\bclosed\b", t):
        return "close_ncr", 0.9
    if _has(r"\b(approve|reject|sign\s*-?\s*off|signoff|verify)\b", t):
        return "signoff", 0.9
    if _has(r"\b(attach|upload|evidence|photo|picture|image|document|test\s+report|lab\s+report)\b", t) \
            or ent.FILE_RE.search(t):
        return "add_evidence", 0.85
    if _has(r"\b(mark|set)\b.*\b(done|complete|completed|finished)\b", t) or \
            _has(r"\b(action|fix|repair|work)\b.*\b(is\s+)?(done|complete|completed|finished)\b", t) or \
            _has(r"^(it'?s\s+|it\s+is\s+)?(done|completed|finished|fixed)\b", t):
        return "complete_action", 0.85
    if _has(r"\b(corrective\s+action|add\s+(an?\s+)?action|propose|remedy)\b", t):
        return "add_action", 0.85
    if _has(r"\b(raise|create|log|register|new)\b.*\b(ncr|non[\s\-]?conformance|defect|issue)\b", t) or \
            _has(r"\b(report)\s+(an?\s+)?(ncr|defect|non[\s\-]?conformance|issue)\b", t):
        return "raise_ncr", 0.9
    if has_id:
        return "show_ncr", 0.8 if _has(r"\b(show|status|detail|details|what|check|open|view)\b", t) else 0.6
    return "unknown", 0.0


def parse(text: str, context: dict | None = None, llm=None) -> NLUResult:
    """Main entry point.

    ``context`` is accepted for future use (e.g. giving the LLM the last turn).
    ``llm`` is an optional object with ``classify(text, intents) -> str | None``.
    """
    intent, conf = classify_rules(text)
    entities = ent.extract_all(text)
    if intent == "unknown" and llm is not None and (text or "").strip():
        guess = llm.classify(text, INTENT_DESCRIPTIONS)
        if guess in INTENTS and guess != "unknown":
            return NLUResult(guess, entities, 0.6, "llm")
    return NLUResult(intent, entities, conf, "rules" if intent != "unknown" else "none")
