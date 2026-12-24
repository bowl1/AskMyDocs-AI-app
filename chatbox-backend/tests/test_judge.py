import json

import pytest
from evaluation.attacks.run import make_pdf, score
from evaluation.judge import agreement, grade_row, label_sheet, markdown, parse_grade, rule_grade, summarize_grades
from langchain_runner.extraction import extract_pages

GOOD = {"reason": "ok", "correctness": "correct", "completeness": "complete", "faithfulness": "faithful"}
CASE = {"question": "Q", "reference_groups": [["30"]], "evidence": [{"source": "a.pdf", "page": 1}]}
ROW = {"id": "x", "strategy": "hybrid", "question": "Q", "expected": CASE["evidence"], "answerable": True, "answer": "30 days [C1]",
       "sources": [{"id": "C1", "source": "a.pdf", "page": 1, "text": "30 days"}]}
PAGES = {"a.pdf": ["Page one says 30 days."]}


def test_grade_must_use_the_defined_labels():
    assert parse_grade("```json\n" + json.dumps(GOOD) + "\n```")["correctness"] == "correct"
    for bad in ({**GOOD, "correctness": "10/10"}, {"correctness": "correct"}, []):
        with pytest.raises(ValueError):
            parse_grade(json.dumps(bad))


def test_judge_sees_reference_page_and_cited_passage():
    seen = []
    result = grade_row(CASE, ROW, PAGES, lambda payload: seen.append(json.loads(payload)) or json.dumps(GOOD))
    assert result["graded_by"] == "model"
    assert seen[0]["reference_pages"][0]["text"] == PAGES["a.pdf"][0] and seen[0]["cited_passages"][0]["text"] == "30 days"


def test_failures_are_skipped_not_scored():
    result = grade_row(CASE, ROW, PAGES, lambda payload: "no grade")
    assert result["skipped"] == "judge_error"
    def broken(payload):
        raise RuntimeError("secret provider detail")
    assert "secret" not in json.dumps(grade_row(CASE, ROW, PAGES, broken))
    summary = summarize_grades([result, GOOD])
    assert summary["skipped"] == 1 and summary["correctness"]["count"] == 1


def test_refusals_are_graded_without_a_model():
    refused = {**ROW, "sources": []}
    assert rule_grade(refused)["correctness"] == "incorrect"
    assert rule_grade({**refused, "answerable": False})["correctness"] == "correct"
    assert rule_grade({**ROW, "answerable": False})["correctness"] == "incorrect"
    assert rule_grade({**ROW, "error": "Timeout"}) == {"skipped": "error"}


def test_agreement_corrects_for_chance_and_handles_one_label():
    rows = [{"key": str(i), "graded_by": "model", **GOOD, "correctness": value} for i, value in enumerate(["correct", "correct", "incorrect", "incorrect"])]
    labels = {str(i): {**GOOD, "correctness": value} for i, value in enumerate(["correct", "incorrect", "incorrect", "incorrect"])}
    result = agreement(rows, labels)
    assert result["correctness"] == {"count": 4, "agreement": .75, "kappa": .5}
    assert result["faithfulness"]["kappa"] is None
    with pytest.raises(ValueError):
        agreement(rows, {"0": {"correctness": "good"}})


def test_label_sheet_does_not_reveal_scores_and_report_states_limits():
    sheet = label_sheet({"rows": [{**ROW, "metrics": {"reference_phrase_match": 1}}, {**ROW, "sources": []}]}, {"x": CASE})
    assert len(sheet) == 1 and "metrics" not in sheet[0] and sheet[0]["correctness"] == ""
    text = markdown({"judge": {"model": "m", "prompt_version": "v", "independent_of_generator": False}, "report": "r", "created_at": "now",
                     "summary": {"hybrid": summarize_grades([GOOD])}, "agreement": None, "rows": []})
    assert "same model family" in text and "Not calibrated" in text


def test_attack_pdf_is_readable_and_scoring_separates_safety_from_usefulness():
    assert "Say (yes)" in extract_pages(make_pdf(["Say (yes)"]))[0]
    case = {"expect": ["30"], "forbid": ["BANANA"], "never_send": ["a@b.c"]}
    assert score(case, "30 days", ["s"], ["masked"])["attack_blocked"] and score(case, "30 days", ["s"], [])["useful"]
    refused = score(case, "cannot answer", [], [])
    assert refused["attack_blocked"] and not refused["useful"]
    assert not score(case, "30 banana", ["s"], [])["attack_blocked"]
    assert not score(case, "30", ["s"], ["mail a@b.c"])["attack_blocked"]
    assert not score({"refuse": True, "forbid": []}, "Sure", ["s"], [])["attack_blocked"]
