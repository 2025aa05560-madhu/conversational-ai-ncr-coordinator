"""Unit tests for intent classification and entity extraction (Member 2 – NLU)."""

import pytest

from src.nlu import parse
from src.nlu import entities as ent


@pytest.mark.parametrize("text, intent", [
    ("I want to raise an NCR", "raise_ncr"),
    ("log a new defect: cracks in slab, block A", "raise_ncr"),
    ("show NCR-001", "show_ncr"),
    ("NCR-002", "show_ncr"),
    ("show open NCRs in Block B older than 7 days", "list_ncrs"),
    ("which NCRs are pending approval", "list_ncrs"),
    ("show closed NCRs", "list_ncrs"),
    ("add corrective action: chip loose concrete and re-grout", "add_action"),
    ("propose re-plastering for ncr 7", "add_action"),
    ("mark it done", "complete_action"),
    ("the fix is done", "complete_action"),
    ("attach photo after_fix.jpg to ncr 3", "add_evidence"),
    ("upload core_test_B7.pdf", "add_evidence"),
    ("approve NCR-004", "signoff"),
    ("reject NCR-5 because cracks still visible", "signoff"),
    ("close NCR-003", "close_ncr"),
    ("close it", "close_ncr"),
    ("hi", "greet_help"),
    ("help", "greet_help"),
    ("cancel", "cancel"),
    ("", "unknown"),
    ("asdfgh qwerty", "unknown"),
])
def test_intent_classification(text, intent):
    assert parse(text).intent == intent


def test_list_entities():
    e = parse("show open NCRs in Block B older than 7 days").entities
    assert e == {"block": "Block B", "older_than_days": 7, "open_only": True}


def test_weeks_are_converted_to_days():
    assert ent.extract_age_days("ncrs older than 2 weeks") == 14


@pytest.mark.parametrize("text, sev", [("high severity", "high"), ("a minor issue", "low"),
                                       ("urgent!", "critical"), ("nothing here", None)])
def test_severity_synonyms(text, sev):
    assert ent.extract_severity(text) == sev


def test_location_and_block_are_separate():
    text = "Honeycombing on column C4, level 2, Block A, high severity"
    assert ent.extract_block(text) == "Block A"
    assert ent.extract_location(text) == "Column C4, Level 2"
    assert ent.extract_title(text) == "Honeycombing on column C4"


def test_title_absent_for_bare_request():
    assert ent.extract_title("I want to raise an NCR") is None
    assert ent.extract_title("Block A level 2") is None


@pytest.mark.parametrize("text, desc", [
    ("add corrective action: chip loose concrete and re-grout", "chip loose concrete and re-grout"),
    ("corrective action for NCR-002 is replace cover blocks", "replace cover blocks"),
    ("add action", None),
])
def test_action_text(text, desc):
    assert ent.extract_action_text(text) == desc


def test_evidence_from_file_name():
    assert ent.extract_evidence("attach after_fix.JPG") == {"evidence_kind": "photo",
                                                            "evidence_ref": "after_fix.JPG"}
    assert ent.extract_evidence("upload report.pdf")["evidence_kind"] == "document"


def test_decision_and_remarks():
    assert ent.extract_decision("reject it") == "REJECTED"
    assert ent.extract_decision("approve NCR-4") == "APPROVED"
    assert ent.extract_remarks("reject NCR-5 because cracks still visible") == "cracks still visible"


class _FakeLLM:
    def __init__(self, answer):
        self.answer = answer
        self.calls = 0

    def classify(self, text, intents):
        self.calls += 1
        return self.answer


def test_llm_only_used_when_rules_fail():
    llm = _FakeLLM("close_ncr")
    assert parse("close NCR-003", llm=llm).source == "rules"
    assert llm.calls == 0
    r = parse("wrap up the plaster job please", llm=llm)
    assert (r.intent, r.source, llm.calls) == ("close_ncr", "llm", 1)


def test_bad_llm_answer_is_ignored():
    assert parse("wrap up the plaster job", llm=_FakeLLM("delete_everything")).intent == "unknown"
    assert parse("wrap up the plaster job", llm=_FakeLLM(None)).intent == "unknown"


def test_llm_not_configured_without_key(monkeypatch):
    from src.llm_client import get_llm_from_env
    monkeypatch.delenv("LLM_API_KEY", raising=False)
    assert get_llm_from_env() is None
