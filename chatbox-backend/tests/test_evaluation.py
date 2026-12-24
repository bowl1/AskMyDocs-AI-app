"""评测器自身也要验证：错误指标会把系统问题包装成虚假的质量提升。"""
from io import BytesIO
from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest
from langchain_core.documents import Document
from pypdf import PdfReader, PdfWriter

from evaluation.fixtures import load_dataset, document_bytes
from evaluation.metrics import aggregate, answer_metrics, phrase_match, retrieval_metrics
from langchain_runner import qa, vectorstore
from langchain_runner.retrieval import bm25_rank, fuse_rankings, tokens
from langchain_runner.usage import UsageCounter


def doc(text, order, session="alice"):
    return Document(page_content=text, metadata={"document_id": "doc", "chunk_order": order,
        "session_id": session, "source": "a.pdf", "page": order + 1})


def test_original_pdfs_are_readable_and_annotations_have_valid_pages():
    corpus, dataset = load_dataset()
    assert len(corpus["documents"]) == 2
    assert len(dataset["cases"]) == 40
    assert len({case["category"] for case in dataset["cases"]}) == 6
    for document in corpus["documents"]:
        pdf = PdfReader(BytesIO(document_bytes(document)))
        assert len(pdf.pages) == document["page_count"]
        assert any((page.extract_text() or "").strip() for page in pdf.pages)


def test_recall_uses_file_and_page_and_deduplicates_chunks():
    expected = [{"source": "a.pdf", "page": 2}, {"source": "b.pdf", "page": 2}]
    result = retrieval_metrics(expected, [{"source": "a.pdf", "page": 2}] * 2)
    assert result == {"page_recall_at_4": .5, "all_evidence_at_4": 0, "mrr_at_4": 1}
    assert retrieval_metrics([], [])["page_recall_at_4"] is None


def test_phrase_matching_is_explicit_proxy_with_alias_groups():
    assert phrase_match("Cost: USD 19 per month", [["19"], ["monthly", "per month"]]) == 1
    assert phrase_match("Cost: 219", [["19"]]) == 0
    assert phrase_match("每月49美元", [["49"]]) == 1
    assert phrase_match("通常应在一个月内回应", [["一个月"]]) == 1
    assert phrase_match("No information", []) is None


def test_exceptions_do_not_count_as_correct_refusals():
    case = {"answerable": False, "evidence": [], "reference_groups": []}
    assert answer_metrics(case, "", [], error="TimeoutError")["correct_refusal"] is None
    assert answer_metrics(case, qa.REFUSAL, [])["correct_refusal"] == 1


def test_aggregation_excludes_non_applicable_values_but_reports_denominator():
    result = aggregate([{"metrics": {"mrr": 1}}, {"metrics": {"mrr": 0}}, {"metrics": {"mrr": None}}])
    assert result["mrr"] == {"mean": .5, "count": 2}


def test_bm25_distinguishes_identifiers_and_skips_zero_matches():
    unrelated = doc("Device NX-17 needs maintenance every 30 days", 0)
    correct = doc("Device NX-7 needs maintenance every 90 days", 1)
    assert bm25_rank("NX-7", [unrelated, correct]) == [correct]
    assert bm25_rank("nonexistent", [correct]) == []
    assert "保留" in tokens("文档保留多久")


def test_rrf_deduplicates_each_list_and_combines_support():
    first, second = doc("first", 0), doc("second", 1)
    assert fuse_rankings([[first, first, second], [second]], k=2) == [second, first]


def test_hybrid_queries_use_identical_session_and_document_scope(monkeypatch):
    store = MagicMock()
    store.similarity_search.return_value = [doc("Dense candidate", 0)]
    monkeypatch.setattr(vectorstore, "get_store", lambda: store)
    load = MagicMock(return_value=[doc("NX-7", 1)])
    monkeypatch.setattr(vectorstore, "session_docs", load)
    result = vectorstore.retrieve("NX-7", "alice", ["doc"], strategy="hybrid")
    assert len(result) == 2
    load.assert_called_once_with("alice", ["doc"])
    assert store.similarity_search.call_args.kwargs["filter"] == vectorstore.scope("alice", ["doc"])
    with pytest.raises(ValueError):
        vectorstore.retrieve("NX-7", "alice", strategy="unknown")


def test_hybrid_is_the_default_strategy(monkeypatch):
    monkeypatch.delenv("RETRIEVAL_STRATEGY", raising=False)
    store = MagicMock()
    store.similarity_search.return_value = []
    monkeypatch.setattr(vectorstore, "get_store", lambda: store)
    monkeypatch.setattr(vectorstore, "session_docs", lambda *args: [doc("NX-7", 1)])
    # 向量检索没有结果时，只有 hybrid 会返回词法匹配。
    assert len(vectorstore.retrieve("NX-7", "alice")) == 1


def test_usage_is_unknown_when_provider_does_not_return_it():
    counter = UsageCounter()
    counter.on_llm_end(SimpleNamespace(llm_output={}, generations=[]))
    assert counter.snapshot()["input_tokens"] is None
    assert counter.snapshot()["usage_complete"] is False
    counter.on_llm_end(SimpleNamespace(llm_output={"token_usage": {"prompt_tokens": 30, "completion_tokens": 10}}, generations=[]))
    assert counter.snapshot()["input_tokens"] == 30
    assert counter.snapshot()["calls_with_usage"] == 1


def test_qa_diagnostics_record_real_search_inputs_without_changing_response(monkeypatch):
    evidence = doc("Fact", 0)
    retrieve = MagicMock(return_value=[evidence])
    monkeypatch.setattr(qa, "retrieve", retrieve)
    chain = MagicMock()
    chain.invoke.return_value = '{"claims":[{"text":"Fact","citation_ids":["C1"]}]}'
    verify = MagicMock()
    evidence.page_content = "Fact in this document."
    verify.invoke.return_value = '{"verdicts":[{"claim_index":0,"status":"supported","evidence":[{"citation_id":"C1","quote":"Fact in this document."}]}]}'
    monkeypatch.setattr(qa, "expand_context", lambda docs, *args: docs)
    monkeypatch.setattr(qa, "get_chain", lambda name: verify if name == "verify" else chain)
    trace = {}
    answer, sources = qa.answer_with_context("Question", "English", "Formal", "alice",
        retrieval_strategy="hybrid", diagnostics=trace)
    retrieve.assert_called_once_with("Question", "alice", None, strategy="hybrid")
    assert sources[0]["page"] == 1
    assert trace["retrieved"] == [{"source": "a.pdf", "page": 1}]
    assert trace["search_question"] == "Question"
    assert trace["retrieval_seconds"] >= 0


def test_original_pdf_loader_verifies_bytes_pages_and_directory(tmp_path):
    import hashlib
    from evaluation.fixtures import document_bytes
    writer = PdfWriter()
    writer.add_blank_page(width=100, height=100)
    output = BytesIO()
    writer.write(output)
    data = output.getvalue()
    (tmp_path / "sample.pdf").write_bytes(data)
    descriptor = {"filename": "sample.pdf", "pdf": "sample.pdf", "page_count": 1,
                  "sha256": hashlib.sha256(data).hexdigest()}
    assert document_bytes(descriptor, tmp_path) == data
    with pytest.raises(ValueError, match="fingerprint"):
        document_bytes({**descriptor, "sha256": "wrong"}, tmp_path)
    with pytest.raises(ValueError, match="page count"):
        document_bytes({**descriptor, "page_count": 2}, tmp_path)
    with pytest.raises(ValueError, match="inside"):
        document_bytes({**descriptor, "pdf": "../other.pdf"}, tmp_path)
    with pytest.raises(ValueError, match="Missing local PDF"):
        document_bytes({**descriptor, "pdf": "missing.pdf"}, tmp_path)


def test_loading_external_dataset_does_not_replace_original_bytes(tmp_path):
    import hashlib
    import json
    writer = PdfWriter()
    writer.add_blank_page(width=100, height=100)
    writer.add_blank_page(width=100, height=100)
    output = BytesIO()
    writer.write(output)
    data = output.getvalue()
    (tmp_path / "sample.pdf").write_bytes(data)
    descriptor = {"id": "real", "filename": "sample.pdf", "pdf": "sample.pdf", "page_count": 2,
                  "sha256": hashlib.sha256(data).hexdigest()}
    (tmp_path / "corpus.json").write_text(json.dumps({"documents": [descriptor]}))
    (tmp_path / "cases.json").write_text(json.dumps({"cases": [{"id": "r1", "document_ids": ["real"],
        "answerable": True, "evidence": [{"source": "sample.pdf", "page": 2}]}]}))
    corpus, cases = load_dataset(tmp_path)
    assert corpus["documents"][0]["sha256"] == descriptor["sha256"]
    assert cases["cases"][0]["evidence"][0]["page"] == 2
    assert (tmp_path / "sample.pdf").read_bytes() == data



def test_excerpt_citations_match_local_and_original_pages():
    # 使用仓库中真实保留的文件，防止调整节选后忘记同步参考页码。
    from evaluation.fixtures import ROOT, document_bytes
    corpus, dataset = load_dataset(ROOT / "real")
    law = next(doc for doc in corpus["documents"] if doc["id"] == "gdpr")
    assert law["page_count"] == 9
    assert [item["original_pdf_page"] for item in law["page_map"]] == list(range(39, 48))
    law_cases = [case for case in dataset["cases"] if any(ref["source"] == law["filename"] for ref in case["evidence"])]
    assert len(law_cases) == 18
    for case in law_cases:
        for ref in case["evidence"]:
            if ref["source"] == law["filename"]:
                assert ref["original_pdf_page"] == ref["page"] + 38
    for document in corpus["documents"]:
        reader = PdfReader(BytesIO(document_bytes(document, ROOT / "real")))
        assert len(reader.pages) <= 30
