import json
from decimal import Decimal
from unittest.mock import MagicMock

import pytest
from langchain_core.documents import Document
from langchain_runner import qa
from langchain_runner.grounding import numeric_values, supported_claims


def doc(text, order=0, page=1, session="alice"):
    return Document(page_content=text, metadata={"document_id": "paper", "session_id": session,
        "chunk_order": order, "page": page, "source": "paper.pdf"})


def verdict(quote, status="supported"):
    return json.dumps({"verdicts": [{"claim_index": 0, "status": status,
        "evidence": [{"citation_id": "C1", "quote": quote}]}]})


def test_number_guard_rejects_fifty_even_if_verifier_approves():
    text = "A forced split is applied above 70% of the total samples."
    claims = [{"text": "A forced split is applied above 50%.", "citation_ids": ["C1"]}]
    accepted, reasons = supported_claims(claims, verdict(text), {"C1": doc(text)})
    assert accepted == []
    assert reasons[0]["reason"] == "unsupported_number"
    assert Decimal("0.7") in numeric_values("70 percent")
    assert numeric_values("The ratio is 0.7") <= numeric_values(text)


def test_fabricated_quote_is_not_accepted():
    claims = [{"text": "The period is one month.", "citation_ids": ["C1"]}]
    accepted, reasons = supported_claims(claims, verdict("The period is one month."), {"C1": doc("No deadline is specified here.")})
    assert accepted == []
    assert reasons[0]["reason"] == "invalid_support_quote"


def test_incomplete_or_duplicate_verdicts_fail_closed():
    claims = [{"text": "A fact", "citation_ids": ["C1"]}]
    with pytest.raises(ValueError):
        supported_claims(claims, '{"verdicts":[]}', {"C1": doc("A fact is supported.")})


def test_qa_filters_unsupported_claim_and_drops_its_citation(monkeypatch):
    documents = [doc("The retention period is 30 days.", 0), doc("No price is stated in this passage.", 1)]
    monkeypatch.setattr(qa, "retrieve", lambda *args: documents)
    monkeypatch.setattr(qa, "expand_context", lambda docs, *args: docs)
    answer, verify = MagicMock(), MagicMock()
    answer.invoke.return_value = json.dumps({"claims": [
        {"text": "The retention period is 30 days.", "citation_ids": ["C1"]},
        {"text": "The price is 50 dollars.", "citation_ids": ["C2"]}]})
    verify.invoke.return_value = json.dumps({"verdicts": [
        {"claim_index": 0, "status": "supported", "evidence": [{"citation_id": "C1", "quote": documents[0].page_content}]},
        {"claim_index": 1, "status": "insufficient", "evidence": []}]})
    monkeypatch.setattr(qa, "get_chain", lambda name: verify if name == "verify" else answer)
    reply, sources = qa.answer_with_context("What are the period and price?", "English", "Formal", "alice")
    assert "30 days" in reply and "50" not in reply
    assert [source["id"] for source in sources] == ["C1"]


def test_spelled_number_and_percentage_equivalence():
    assert numeric_values("Respond within 1 month") <= numeric_values("Respond within one month")
    assert numeric_values("70%") == numeric_values("0.7")


def test_verifier_cannot_repeat_an_index_to_skip_another_claim():
    claims = [{"text": "A fact", "citation_ids": ["C1"]}] * 2
    raw = json.dumps({"verdicts": [
        {"claim_index": 0, "status": "insufficient"},
        {"claim_index": 0, "status": "insufficient"}]})
    with pytest.raises(ValueError, match="index"):
        supported_claims(claims, raw, {"C1": doc("A fact is supported.")})


def check(text, evidence_text, question=""):
    claims = [{"text": text, "citation_ids": ["C1"]}]
    return supported_claims(claims, verdict(evidence_text), {"C1": doc(evidence_text)}, question)[0]


def test_locator_from_question_is_not_treated_as_an_unsupported_value():
    table = "DRS-auto 0.0179 0.699 on the full grouping comparison"
    claim = "According to Table 7, DRS-auto has a test MSE of 0.0179."
    assert check(claim, table, "According to Table 7, what is the MSE?")
    # 用户未提到、证据也没有的编号仍被拒绝。
    assert not check(claim, table, "What is the MSE?")
    period = "at the latest within one month, having regard to paragraph 2"
    assert check("Under Article 14(3)(a), the limit is one month.", period, "What does Article 14(3)(a) say?")
    assert check("第14条第3款规定最迟为1个月。", period, "第14条第3款规定的期限是多久？")


def test_question_cannot_supply_ordinary_values():
    text = "A forced split is applied above 70% of samples."
    assert not check("The limit is 50% of samples.", text, "Is the limit 50% in Section 7.3?")
    # 问题中的编号不能为同值的普通数字背书。
    assert not check("There are 9 clusters.", text, "How many clusters are in Table 9?")


def test_numbers_adjacent_to_chinese_text_are_checked():
    text = "A forced split is applied above 70% of samples."
    assert check("强制分裂比例为70%。", text)
    assert not check("强制分裂比例为50%。", text)


def test_quote_matching_tolerates_only_pdf_whitespace_noise():
    passage = "at least the r ight to obtain human inter vention"
    claims = [{"text": "Human intervention is a right.", "citation_ids": ["C1"]}]
    assert supported_claims(claims, verdict("the right to obtain human\nintervention"), {"C1": doc(passage)})[0]
    assert not supported_claims(claims, verdict("the right to refuse human intervention"), {"C1": doc(passage)})[0]


def test_located_quote_is_a_verbatim_passage_with_original_line_breaks():
    from langchain_runner.grounding import locate_quote
    passage = "Intro.\nThe con\ufb01rmed right to obtain human\nintervention applies. End."
    located = locate_quote("The confirmed right to obtain human intervention", passage)
    assert located == "The con\ufb01rmed right to obtain human\nintervention"
    assert located in passage
    assert locate_quote("a right that is absent", passage) is None


def test_accepted_claim_carries_its_own_quotes():
    text = "The period is one month. It may be extended."
    claims = [{"text": "The period is one month.", "citation_ids": ["C1"]}]
    accepted, _ = supported_claims(claims, verdict("The period is one month."), {"C1": doc(text)})
    assert accepted[0]["quotes"] == [{"citation_id": "C1", "text": "The period is one month."}]
    assert "quotes" not in claims[0]
