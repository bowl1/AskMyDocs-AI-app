import re

import pytest

from evaluation.fixtures import DEFAULT_DATASET, document_bytes, load_dataset
from langchain_runner.extraction import _clean, extract_pages


@pytest.fixture(scope="module")
def pages():
    corpus, _ = load_dataset()
    return {doc["id"]: extract_pages(document_bytes(doc, DEFAULT_DATASET)) for doc in corpus["documents"]}


def test_kerned_words_are_not_split(pages):
    text = "\n".join(pages["gdpr"])
    assert "take appropriate measures to provide any information referred to in Articles 13 and 14" in text
    assert not re.search(r"\bAr ticle|\binf or|\br ights|\bpro vid", text)


def test_tightly_spaced_words_are_not_joined(pages):
    text = "\n".join(pages["thesis"])
    assert "Accurate short-term wind power forecasting is essential for grid dispatch" in text
    assert not re.search(r"[A-Za-z]{25,}", text)


def test_page_numbers_and_control_characters(pages):
    assert len(pages["gdpr"]) == 9
    assert len(pages["thesis"]) == 19
    assert not re.search(r"[\x00-\x08\r]", "".join(pages["gdpr"] + pages["thesis"]))


def test_line_end_hyphen_is_restored():
    assert _clean("central\x02ising data\r\nnext") == "central-\nising data\nnext"
