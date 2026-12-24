import json
from unittest.mock import MagicMock

import pytest
from langchain_core.documents import Document
from langchain_runner import qa, vectorstore


def doc(text, order=0, page=1, **extra):
    return Document(page_content=text, metadata={"document_id": "paper", "session_id": "alice",
        "chunk_order": order, "page": page, "source": "paper.pdf", **extra})


def test_follow_up_retrieval_skips_seen_chunks(monkeypatch):
    monkeypatch.delenv("RETRIEVAL_STRATEGY", raising=False)
    docs = [doc(f"alpha passage {i}", i) for i in range(6)]
    store = MagicMock()
    store.similarity_search.return_value = docs
    monkeypatch.setattr(vectorstore, "get_store", lambda: store)
    lexical = MagicMock(return_value=docs)
    monkeypatch.setattr(vectorstore, "session_docs", lexical)
    seen = {("alice", "paper", order) for order in range(4)}
    assert [d.metadata["chunk_order"] for d in vectorstore.retrieve("alpha", "alice", exclude=frozenset(seen))] == [4, 5]
    lexical.assert_called_once()


def answer(claims, missing=()):
    return json.dumps({"claims": [{"text": text, "citation_ids": [key]} for text, key in claims], "missing": list(missing)})


def verdicts(quotes, unanswered=()):
    return json.dumps({"verdicts": [{"claim_index": i, "status": "supported", "evidence": [{"citation_id": key, "quote": quote}]}
        for i, (key, quote) in enumerate(quotes)], "unanswered": list(unanswered)})


FIRST, SECOND = "The model is an LSTM network.", "The data set is unusually clean."


GAP = {"part": "data limitation", "query": "limitations of data"}


@pytest.fixture
def pipeline(monkeypatch):
    def build(answers, checks, rounds):
        chains = {"qa": MagicMock(), "verify": MagicMock()}
        chains["qa"].invoke.side_effect, chains["verify"].invoke.side_effect = answers, checks
        retrieve = MagicMock(side_effect=rounds)
        monkeypatch.setattr(qa, "retrieve", retrieve)
        monkeypatch.setattr(qa, "expand_context", lambda docs, *args: docs)
        monkeypatch.setattr(qa, "get_chain", chains.__getitem__)
        return retrieve, chains
    return build


def ask(trace=None):
    return qa.answer_with_context("Which model, and which limitation?", "English", "Formal", "alice", diagnostics=trace)


def test_complete_answer_does_not_trigger_follow_up(pipeline):
    retrieve, chains = pipeline([answer([(FIRST, "C1")])], [verdicts([("C1", FIRST)])], [[doc(FIRST)]])
    assert ask()[0] == FIRST + " [C1]"
    assert retrieve.call_count == chains["qa"].invoke.call_count == 1


def test_follow_up_adds_the_missing_part_with_its_own_citation(pipeline):
    retrieve, _ = pipeline([answer([(FIRST, "C1")]), answer([(SECOND, "C2")])],
                           [verdicts([("C1", FIRST)], [GAP]), verdicts([("C2", SECOND)])], [[doc(FIRST)], [doc(SECOND, 5, 2)]])
    reply, sources = ask()
    assert reply == f"{FIRST} [C1]\n{SECOND} [C2]"
    assert [source["page"] for source in sources] == [1, 2]
    assert retrieve.call_args.args[0] == GAP["query"]
    assert ("alice", "paper", 0) in retrieve.call_args.kwargs["exclude"]


def test_follow_up_runs_once_and_reports_what_is_still_missing(pipeline):
    retrieve, _ = pipeline([answer([(FIRST, "C1")]), answer([], [GAP])], [verdicts([("C1", FIRST)], [GAP])],
                           [[doc(FIRST)], [doc(SECOND, 5)]])
    trace = {}
    reply, _ = ask(trace)
    assert reply.endswith("Not found in the documents: data limitation")
    assert "limitation" not in trace["verified_answer"]
    assert retrieve.call_count == 2


def test_empty_first_round_can_be_rescued_or_refused(pipeline):
    pipeline([answer([], [GAP]), answer([(SECOND, "C2")])], [verdicts([("C2", SECOND)])], [[doc(FIRST)], [doc(SECOND, 5)]])
    assert ask()[0] == SECOND + " [C2]"
    pipeline([answer([], [GAP]), answer([], [GAP])], [], [[doc(FIRST)], [doc(SECOND, 5)]])
    assert ask() == (qa.REFUSAL, [])


def test_invalid_follow_up_keeps_verified_first_round(pipeline):
    pipeline([answer([(FIRST, "C1")]), "not JSON"], [verdicts([("C1", FIRST)], [GAP])], [[doc(FIRST)], [doc(SECOND, 5)]])
    reply, sources = ask()
    assert reply.startswith(FIRST) and "Not found" in reply
    assert [source["id"] for source in sources] == ["C1"]


def test_stream_publishes_only_after_verification(pipeline):
    _, chains = pipeline([answer([(FIRST, "C1")])], [verdicts([("C1", FIRST)])], [[doc(FIRST)]])
    events = []
    def receive(kind, data):
        if kind == "claim":
            assert chains["verify"].invoke.call_count == 1
        events.append((kind, data))
    qa.answer_with_context("Which model?", "English", "Formal", "alice", on_event=receive)
    assert [data["text"] for kind, data in events if kind == "claim"] == [FIRST + " [C1]"]


def test_cancel_after_draft_skips_verification(pipeline):
    from threading import Event
    from langchain_runner.events import OperationCancelled
    cancelled = Event()
    _, chains = pipeline([], [], [[doc(FIRST)]])
    def draft(*args, **kwargs):
        cancelled.set()
        return answer([(FIRST, "C1")])
    chains["qa"].invoke.side_effect = draft
    with pytest.raises(OperationCancelled):
        qa.answer_with_context("Which model?", "English", "Formal", "alice", cancel_event=cancelled)
    chains["verify"].invoke.assert_not_called()


def test_cancel_after_verified_claim_skips_follow_up(pipeline):
    from threading import Event
    from langchain_runner.events import OperationCancelled
    cancelled = Event()
    retrieve, _ = pipeline([answer([(FIRST, "C1")])], [verdicts([("C1", FIRST)], [GAP])], [[doc(FIRST)]])
    def receive(kind, data):
        if kind == "claim":
            cancelled.set()
    with pytest.raises(OperationCancelled):
        qa.answer_with_context("Which model and limitation?", "English", "Formal", "alice", on_event=receive, cancel_event=cancelled)
    assert retrieve.call_count == 1
