from unittest.mock import MagicMock

from langchain_core.documents import Document
from langchain_runner import vectorstore
from langchain_runner.chunking import HARD_LIMIT, sentence_span, split_page


def doc(text, order=0, page=1, session="alice"):
    return Document(page_content=text, metadata={"document_id": "paper", "session_id": session,
        "chunk_order": order, "page": page, "source": "paper.pdf"})


def test_sentence_window_preserves_threshold_clause_without_enlarging_anchors():
    threshold = "A forced split is applied if the current cluster contains more than 70% of all samples."
    text = "Earlier details. " * 70 + threshold + " Later details. " * 50
    chunks = split_page(text)
    assert all(len(chunk) <= HARD_LIMIT for chunk in chunks)
    middle = text.index("current cluster")
    left, right = sentence_span(text, middle, middle + len("current cluster"))
    assert threshold in text[left:right]
    decimal = "The threshold is 0.45. This is a separate sentence."
    left, right = sentence_span(decimal, decimal.index("0.45"), decimal.index("0.45") + 4)
    assert "0.45." in decimal[left:right]
    assert all(len(chunk) <= HARD_LIMIT for chunk in split_page("x" * 5000))


def test_expansion_stays_in_document_page_and_session(monkeypatch):
    left, anchor, right = doc("The subject is a controller.", 0), doc("The controller must respond", 1), doc("within one month of receipt.", 2)
    other_page = doc("Other page", 3, page=2)
    load = MagicMock(return_value=[right, left, other_page, anchor])
    monkeypatch.setattr(vectorstore, "session_docs", load)
    result = vectorstore.expand_context([anchor], "alice", ["paper"])
    load.assert_called_once_with("alice", ["paper"])
    assert len(result) == 1
    assert "within one month" in result[0].page_content
    assert "Other page" not in result[0].page_content
    assert result[0].metadata["page"] == 1
    assert vectorstore.expand_context([doc("Private", 1, session="bob")], "alice", ["paper"]) == []


def test_expansion_deduplicates_covered_anchors_and_does_not_trim_letters(monkeypatch):
    docs = [doc("data", 0), doc("and evidence", 1)]
    monkeypatch.setattr(vectorstore, "session_docs", lambda *args: docs)
    result = vectorstore.expand_context(docs, "alice")
    assert len(result) == 1
    assert result[0].page_content == "data\nand evidence"
