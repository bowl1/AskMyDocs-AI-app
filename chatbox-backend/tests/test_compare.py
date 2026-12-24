import json

import pytest


def test_equivalent_page_scoring_keeps_strict_reference_separate():
    from evaluation.metrics import answer_metrics, retrieval_metrics
    reference = [{"source": "paper.pdf", "page": 2}]
    cited = [{"source": "paper.pdf", "page": 2}, {"source": "paper.pdf", "page": 3}]
    case = {"answerable": True, "evidence": reference, "reference_groups": [["400"]]}
    strict = answer_metrics(case, "400 turbines", cited)
    groups = [[{"source": "paper.pdf", "page": 2}, {"source": "paper.pdf", "page": 3}]]
    equivalent = answer_metrics({**case, "evidence_groups": groups}, "400 turbines", cited)
    assert strict["citation_page_precision"] == .5
    assert equivalent["citation_page_precision"] == 1
    assert retrieval_metrics(reference, cited[1:])["page_recall_at_4"] == 0
    assert retrieval_metrics(reference, cited[1:], groups)["page_recall_at_4"] == 1
    assert "evidence_groups" not in case


def test_alternative_annotation_quotes_exist_in_original_pdf():
    from io import BytesIO
    from pypdf import PdfReader
    from evaluation.fixtures import DEFAULT_DATASET, document_bytes, load_dataset
    from langchain_runner.grounding import normalized
    corpus, _ = load_dataset()
    document = next(doc for doc in corpus["documents"] if doc["id"] == "thesis")
    reader = PdfReader(BytesIO(document_bytes(document)))
    annotations = json.loads((DEFAULT_DATASET / "evidence-alternatives.json").read_text())
    for item in annotations["cases"].values():
        for quote in item["support_quotes"]:
            assert normalized(quote["quote"]) in normalized(reader.pages[quote["page"] - 1].extract_text())


def test_saved_report_comparison_requires_same_frozen_dataset_and_cases():
    import copy
    from evaluation.compare import compare
    from evaluation.fixtures import DEFAULT_DATASET
    baseline = json.loads((DEFAULT_DATASET / "reports/qa.json").read_text())
    original = copy.deepcopy(baseline)
    result = compare(baseline, copy.deepcopy(baseline), DEFAULT_DATASET)
    assert result["strict"]["baseline"] == result["strict"]["candidate"]
    assert result["equivalent"]["baseline"] == result["equivalent"]["candidate"]
    assert baseline == original
    changed = copy.deepcopy(baseline)
    changed["metadata"]["dataset_sha256"]["cases.json"] = "different"
    with pytest.raises(ValueError, match="frozen dataset"):
        compare(baseline, changed, DEFAULT_DATASET)
    changed = copy.deepcopy(baseline)
    changed["rows"].pop()
    with pytest.raises(ValueError, match="sets differ"):
        compare(baseline, changed, DEFAULT_DATASET)
