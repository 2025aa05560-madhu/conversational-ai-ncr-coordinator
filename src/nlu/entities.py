"""Entity extraction for NCR conversations (Member 2 – NLU).

Pulls structured values out of free text with regular expressions:
NCR id, block, location, severity, age filter, status filter, evidence
type and reference, sign-off decision, corrective-action text and the
defect title. Everything returned is a plain dict so the dialogue
manager can merge entities across turns.
"""

from __future__ import annotations

import re
from typing import Optional

NCR_ID_RE = re.compile(r"\bncr[\s\-_#]*0*(\d{1,6})\b", re.IGNORECASE)
BLOCK_RE = re.compile(r"\bblock\s+([a-z0-9]{1,3})\b", re.IGNORECASE)
AGE_RE = re.compile(
    r"\b(?:older\s+than|more\s+than|over|for\s+more\s+than)\s+(\d{1,3})\s*(day|days|week|weeks)\b",
    re.IGNORECASE,
)
LOCATION_RE = re.compile(
    r"\b(level|floor|column|beam|slab|wall|unit|room|terrace|lobby|corridor|shaft|"
    r"staircase|basement|podium|footing|grid)\b(\s*[A-Za-z]?\d+[A-Za-z0-9\-]*)?",
    re.IGNORECASE,
)
FILE_RE = re.compile(r"\b[\w\-]+\.(?:jpg|jpeg|png|heic|pdf|docx?|xlsx?|txt)\b", re.IGNORECASE)
URL_RE = re.compile(r"https?://\S+", re.IGNORECASE)

SEVERITY_WORDS = {
    "low": "low", "minor": "low",
    "medium": "medium", "moderate": "medium",
    "high": "high", "major": "high", "serious": "high",
    "critical": "critical", "severe": "critical", "urgent": "critical",
}
SEVERITY_RE = re.compile(r"\b(" + "|".join(SEVERITY_WORDS) + r")\b", re.IGNORECASE)

EVIDENCE_KINDS = {
    "photo": "photo", "picture": "photo", "image": "photo", "pic": "photo",
    "test report": "test_report", "lab report": "test_report", "cube test": "test_report",
    "core test": "test_report",
    "document": "document", "doc": "document", "drawing": "document", "pdf": "document",
    "note": "note", "remark": "note",
}

# Words that carry intent but not defect content; removed when finding a title.
_FILLER = re.compile(
    r"\b(i|we|want|wanna|would|like|need|to|please|can|you|could|an?|the|new|raise|create|"
    r"log|open|report|record|register|ncr|ncrs|non[\s\-]?conformance|for|about|regarding|"
    r"there|is|are|it|on|in|at|of|with|severity|priority|hey|hi|hello|kindly|just)\b",
    re.IGNORECASE,
)


_NOISE_WORDS = {
    "hmm", "hmmm", "umm", "uhh", "err", "erm", "huh", "yep", "nah", "nope", "ok", "okay", "sure", "yeah", "yes", "what", "dunno",
    "maybe", "nothing", "something", "thing", "stuff", "test", "testing", "whatever", "idk",
}


def is_meaningful(text: str, min_words: int = 1) -> bool:
    """True if text has at least ``min_words`` real words (3+ letters, not filler)."""
    words = [w.lower() for w in re.findall(r"[A-Za-z]{3,}", text or "")]
    return len([w for w in words if w not in _NOISE_WORDS]) >= min_words


def extract_ncr_id(text: str) -> Optional[str]:
    m = NCR_ID_RE.search(text or "")
    return f"NCR-{int(m.group(1)):03d}" if m else None


def extract_block(text: str) -> Optional[str]:
    m = BLOCK_RE.search(text or "")
    return f"Block {m.group(1).upper()}" if m else None


def extract_severity(text: str) -> Optional[str]:
    m = SEVERITY_RE.search(text or "")
    return SEVERITY_WORDS[m.group(1).lower()] if m else None


def extract_age_days(text: str) -> Optional[int]:
    m = AGE_RE.search(text or "")
    if m:
        n = int(m.group(1))
        return n * 7 if m.group(2).lower().startswith("week") else n
    if re.search(r"\b(overdue|older than a week|more than a week)\b", text or "", re.IGNORECASE):
        return 7
    return None


def extract_location(text: str) -> Optional[str]:
    parts = []
    for m in LOCATION_RE.finditer(text or ""):
        word = m.group(1).capitalize()
        num = (m.group(2) or "").strip()
        parts.append(f"{word} {num.upper() if len(num) <= 3 else num}".strip())
    return ", ".join(dict.fromkeys(parts)) or None


def extract_status_filter(text: str) -> dict:
    t = (text or "").lower()
    if re.search(r"\bclosed\b", t):
        return {"status": "CLOSED"}
    if re.search(r"\b(pending|awaiting|waiting)\b", t):
        return {"status": "PENDING_APPROVAL"}
    if re.search(r"\b(open|outstanding|unresolved|overdue|active)\b", t):
        return {"open_only": True}
    return {}


def extract_evidence(text: str) -> dict:
    t = (text or "").lower()
    kind = None
    for word, k in sorted(EVIDENCE_KINDS.items(), key=lambda kv: -len(kv[0])):
        if re.search(rf"\b{re.escape(word)}s?\b", t):
            kind = k
            break
    ref = None
    m = FILE_RE.search(text or "") or URL_RE.search(text or "")
    if m:
        ref = m.group(0)
        if kind is None:
            ext = ref.rsplit(".", 1)[-1].lower()
            kind = "photo" if ext in {"jpg", "jpeg", "png", "heic"} else "document"
    elif kind is not None and ":" in (text or ""):
        # e.g. "add note: cracks sealed" -> reference is the text after the colon
        after = text.split(":", 1)[1].strip()
        if after:
            ref = after
    return {"evidence_kind": kind, "evidence_ref": ref}


def extract_decision(text: str) -> Optional[str]:
    t = (text or "").lower()
    if re.search(r"\b(reject|rejected|decline|not\s+approved|not\s+ok)\b", t):
        return "REJECTED"
    if re.search(r"\b(approve|approved|sign\s*-?\s*off|signoff|accept|verified|ok)\b", t):
        return "APPROVED"
    return None


def extract_remarks(text: str) -> str:
    m = re.search(r"\b(?:because|reason|remarks?|as)\b[:\s]+(.+)$", text or "", re.IGNORECASE)
    return m.group(1).strip() if m else ""


def extract_action_text(text: str) -> Optional[str]:
    """Corrective action description, e.g. 'add corrective action: re-grout'."""
    if ":" in (text or ""):
        desc = text.split(":", 1)[1].strip()
        return desc or None
    m = re.search(
        r"\b(?:corrective\s+action|action|fix|remedy|propose|proposed)\b\s*(.+)$",
        text or "",
        re.IGNORECASE,
    )
    if not m:
        return None
    desc = NCR_ID_RE.sub(" ", m.group(1))
    lead = re.compile(r"^\s*(for|to|on|is|will\s+be|should\s+be|would\s+be|of|the|that|:|-)\b\s*",
                      re.IGNORECASE)
    trail = re.compile(r"\s+(for|on|to)\s*$", re.IGNORECASE)
    prev = None
    while prev != desc:
        prev = desc
        desc = lead.sub("", desc).strip(" ,.-")
        desc = trail.sub("", desc).strip(" ,.-")
    return desc or None


def extract_title(text: str) -> Optional[str]:
    """Short defect description for a new NCR.

    Uses the first comma-separated part that still has real words after
    removing block / severity / filler words.
    """
    if not text:
        return None
    if ":" in text:
        text = text.split(":", 1)[1]
    for segment in re.split(r"[,;\n]", text):
        seg = BLOCK_RE.sub("", segment)
        seg = SEVERITY_RE.sub("", seg)
        seg = NCR_ID_RE.sub("", seg)
        content = _FILLER.sub(" ", seg)
        content = LOCATION_RE.sub(" ", content)
        if is_meaningful(content):
            title = re.sub(r"\s+", " ", seg).strip(" .-")
            title = re.sub(r"^(?:i\s+)?(?:want\s+to\s+|need\s+to\s+)?(?:raise|create|log|report)\s+"
                           r"(?:an?\s+)?(?:new\s+)?(?:ncr\s+)?(?:for\s+|about\s+)?",
                           "", title, flags=re.IGNORECASE)
            title = re.sub(r"\b(?:severity|priority)\b", "", title, flags=re.IGNORECASE).strip(" .-")
            return title[:1].upper() + title[1:] if title else None
    return None


def extract_all(text: str) -> dict:
    """Every entity we can find. Missing values are omitted."""
    out = {
        "ncr_id": extract_ncr_id(text),
        "block": extract_block(text),
        "severity": extract_severity(text),
        "location": extract_location(text),
        "older_than_days": extract_age_days(text),
        **extract_status_filter(text),
        **extract_evidence(text),
        "decision": extract_decision(text),
        "remarks": extract_remarks(text),
    }
    return {k: v for k, v in out.items() if v not in (None, "", {})}
