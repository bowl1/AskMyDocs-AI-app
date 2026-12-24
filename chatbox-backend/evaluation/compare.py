"""对保存的两次实测报告比较；等价证据只重算指标，不改写原始答案或调用模型。"""
import argparse
import copy
import hashlib
import json
from pathlib import Path

from .fixtures import DEFAULT_DATASET, load_dataset
from .metrics import aggregate, answer_metrics, page_keys, retrieval_metrics


def score_report(report, cases, annotations=None):
    scored = []
    for row in report["rows"]:
        case = copy.deepcopy(cases[row["id"]])
        alternative = (annotations or {}).get(row["id"], {}).get("evidence_groups")
        if alternative is not None:
            case["evidence_groups"] = alternative
        metrics = retrieval_metrics(case["evidence"], row.get("retrieved", []), alternative)
        if row.get("error"):
            metrics = {key: None for key in metrics}
        if report["mode"] == "qa":
            metrics.update(answer_metrics(case, row.get("verified_answer", row.get("answer", "")), row.get("sources", []), row.get("error")))
        scored.append({"id": row["id"], "strategy": row["strategy"], "metrics": metrics, "error": row.get("error")})
    return {strategy: {"metrics": aggregate([row for row in scored if row["strategy"] == strategy]),
                       "errors": sum(bool(row["error"]) for row in scored if row["strategy"] == strategy)}
            for strategy in sorted({row["strategy"] for row in scored})}


def cost(report):
    names = ["median_seconds", "p95_seconds", "completed_model_calls", "input_tokens", "output_tokens"]
    return {strategy: {name: summary[name] for name in names} for strategy, summary in report["summary"].items()}


def compare(baseline, candidate, dataset_root):
    corpus, dataset = load_dataset(dataset_root)
    cases = {case["id"]: case for case in dataset["cases"]}
    if baseline["mode"] != candidate["mode"]:
        raise ValueError("Report modes differ")
    for name in ("corpus.json", "cases.json"):
        digest = hashlib.sha256((dataset_root / name).read_bytes()).hexdigest()
        if any(report["metadata"]["dataset_sha256"][name] != digest for report in [baseline, candidate]):
            raise ValueError("Reports do not use the same frozen dataset")
    # 候选可以只运行部分策略；基线只取相同策略比较，题目集合仍须完全一致。
    strategies = {row["strategy"] for row in candidate["rows"]}
    baseline = {**baseline, "rows": [row for row in baseline["rows"] if row["strategy"] in strategies],
                "summary": {name: item for name, item in baseline["summary"].items() if name in strategies}}
    if {(row["id"], row["strategy"]) for row in baseline["rows"]} != {(row["id"], row["strategy"]) for row in candidate["rows"]}:
        raise ValueError("Case/strategy sets differ")
    annotation_path = dataset_root / "evidence-alternatives.json"
    annotations = json.loads(annotation_path.read_text())
    documents = {doc["filename"]: doc["page_count"] for doc in corpus["documents"]}
    for case_id, item in annotations["cases"].items():
        if case_id not in cases or not item["evidence_groups"] or not cases[case_id]["answerable"]:
            raise ValueError("Invalid alternative evidence case")
        allowed = set().union(*(page_keys(group) for group in item["evidence_groups"]))
        if not page_keys(cases[case_id]["evidence"]) <= allowed:
            raise ValueError("Alternative evidence must retain all original reference pages")
        for group in item["evidence_groups"]:
            if not group or any(ref["source"] not in documents or not 1 <= ref["page"] <= documents[ref["source"]] for ref in group):
                raise ValueError("Invalid alternative evidence page")
    return {"pipeline": candidate["metadata"].get("pipeline"),
            "cost": {"baseline": cost(baseline), "candidate": cost(candidate)},
            "annotation_sha256": hashlib.sha256(annotation_path.read_bytes()).hexdigest(),
            "note": "Strict comparison keeps original references. Equivalent comparison rescores BOTH reports with the same additional annotations; no answers are changed. All changes were developed on this dataset, not a held-out test.",
            "strict": {"baseline": score_report(baseline, cases), "candidate": score_report(candidate, cases)},
            "equivalent": {"baseline": score_report(baseline, cases, annotations["cases"]),
                           "candidate": score_report(candidate, cases, annotations["cases"])}}


def markdown(result):
    lines = ["# Baseline versus improved pipeline", "", result["note"], "",
             "Candidate pipeline: " + json.dumps(result["pipeline"], ensure_ascii=False) + ". Changes combine every pipeline difference listed here. This is not an ablation attributing gains to a single change.",
             "Under equivalent references, recall measures necessary evidence groups (any accepted page per group), not a count of all alternative pages.", ""]
    for policy in ["strict", "equivalent"]:
        lines += [f"## {policy}", "", "| Run | Strategy | Errors | Page recall@4 | Reference phrase match | Citation precision | Citation recall | False refusal | Correct refusal |", "| --- | --- | --- | --- | --- | --- | --- | --- | --- |"]
        for run in ["baseline", "candidate"]:
            for strategy, summary in result[policy][run].items():
                def value(name):
                    metric = summary["metrics"].get(name, {})
                    return f"{metric['mean']:.3f} (n={metric['count']})" if metric.get("mean") is not None else "N/A"
                names = ["page_recall_at_4", "reference_phrase_match", "citation_page_precision", "citation_page_recall", "false_refusal", "correct_refusal"]
                lines.append(f"| {run} | {strategy} | {summary['errors']} | " + " | ".join(value(name) for name in names) + " |")
        lines.append("")
    lines += ["## Latency and model usage", "", "| Run | Strategy | Median / p95 seconds | Model calls | Input / output tokens |", "| --- | --- | --- | --- | --- |"]
    for run in ["baseline", "candidate"]:
        for strategy, item in result["cost"][run].items():
            lines.append(f"| {run} | {strategy} | {item['median_seconds']:.3f} / {item['p95_seconds']:.3f} | {item['completed_model_calls']} | {item['input_tokens']} / {item['output_tokens']} |")
    return "\n".join(lines) + "\n"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--baseline", required=True)
    parser.add_argument("--candidate", required=True)
    parser.add_argument("--dataset-dir", default=str(DEFAULT_DATASET))
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    result = compare(json.loads(Path(args.baseline).read_text()), json.loads(Path(args.candidate).read_text()), Path(args.dataset_dir))
    result["reports"] = {"baseline": args.baseline, "candidate": args.candidate}
    output = Path(args.output)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.with_suffix(".json").write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n")
    output.with_suffix(".md").write_text(markdown(result))


if __name__ == "__main__":
    main()
