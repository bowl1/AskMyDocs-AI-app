"""运行方式：python -m evaluation.run --mode retrieval

默认只运行本地检索，不发送 LLM 请求。qa 模式显式运行真实模型并消耗 API 额度。
"""
import argparse
import hashlib
import json
import os
import platform
import statistics
import subprocess
import tempfile
import time
from datetime import datetime, timezone
from pathlib import Path

from .fixtures import ROOT, DEFAULT_DATASET, load_dataset, document_bytes
from .metrics import aggregate, answer_metrics, retrieval_metrics


def percentile(values, percentile_value):
    ordered = sorted(values)
    if not ordered:
        return None
    import math
    return ordered[max(0, math.ceil(len(ordered) * percentile_value) - 1)]


def summarize_rows(rows):
    usage = [row.get("usage", {}) for row in rows]
    return {"cases": len(rows), "errors": sum(bool(row.get("error")) for row in rows),
            "metrics": aggregate(rows),
            "median_seconds": statistics.median(row["elapsed_seconds"] for row in rows),
            "p95_seconds": percentile([row["elapsed_seconds"] for row in rows], .95),
            "follow_ups": sum(bool(row.get("follow_up")) for row in rows),
            "completed_model_calls": sum(item.get("completed_model_calls", 0) for item in usage),
            "calls_with_usage": sum(item.get("calls_with_usage", 0) for item in usage),
            "input_tokens": sum(item.get("input_tokens") or 0 for item in usage) if any(item.get("input_tokens") is not None for item in usage) else None,
            "output_tokens": sum(item.get("output_tokens") or 0 for item in usage) if any(item.get("output_tokens") is not None for item in usage) else None}


def markdown(report):
    lines = ["# AskMyDocs evaluation report", "", f"Mode: `{report['mode']}`. Generated: {report['created_at']}.", "",
             "This uses original PDFs with author-created reference questions; it is not an independently reviewed held-out benchmark.", "",
             "- Retrieval mode uses annotated standalone questions for follow-ups; it does not evaluate the question-rewrite model.",
             "- QA mode uses the real rewrite and answer chains. Phrase match is a lexical proxy, not factual correctness.",
             "- Citation metrics compare reference pages, not claim entailment. Unanswerable cases have no retrieval recall target.",
             "- Errors are reported separately and never count as successful refusals. Null means not measured/not applicable.",
             "- Runs are sequential with no repeated trials. Small latency differences should not be treated as statistically significant.", "",
             "## Overall results", "", "| Strategy | Cases / errors | Page recall@4 | All evidence@4 | MRR@4 | Median seconds | p95 seconds |", "| --- | --- | --- | --- | --- | --- | --- |"]
    def metric(summary, name):
        value = summary["metrics"].get(name, {}).get("mean")
        return f"{value:.3f}" if value is not None else "N/A"
    for strategy, summary in report["summary"].items():
        lines.append(f"| {strategy} | {summary['cases']} / {summary['errors']} | {metric(summary, 'page_recall_at_4')} | {metric(summary, 'all_evidence_at_4')} | {metric(summary, 'mrr_at_4')} | {summary['median_seconds']:.4f} | {summary['p95_seconds']:.4f} |")
    if report["mode"] == "qa":
        lines += ["", "| Strategy | Reference phrase match | Citation page precision | Citation page recall | Correct refusal | False refusal | Input / output tokens |", "| --- | --- | --- | --- | --- | --- | --- |"]
        for strategy, summary in report["summary"].items():
            lines.append(f"| {strategy} | {metric(summary, 'reference_phrase_match')} | {metric(summary, 'citation_page_precision')} | {metric(summary, 'citation_page_recall')} | {metric(summary, 'correct_refusal')} | {metric(summary, 'false_refusal')} | {summary['input_tokens']} / {summary['output_tokens']} |")
        lines += ["", "Provider-reported usage is recorded per case in JSON, including whether all completed calls returned usage. Failed attempts may incur unreported tokens. Token counts exclude embeddings and are not an invoice."]
    lines += ["", "## Results by category", "", "| Strategy | Category | Cases | Page recall@4 | All evidence@4 |", "| --- | --- | --- | --- | --- |"]
    for strategy in report["summary"]:
        for category in sorted({row["category"] for row in report["rows"]}):
            subset = [row for row in report["rows"] if row["strategy"] == strategy and row["category"] == category]
            summary = summarize_rows(subset)
            lines.append(f"| {strategy} | {category} | {len(subset)} | {metric(summary, 'page_recall_at_4')} | {metric(summary, 'all_evidence_at_4')} |")
    lines += ["", "## Retrieval failures and errors", ""]
    failures = [row for row in report["rows"] if row.get("error") or row["metrics"].get("all_evidence_at_4") == 0]
    if not failures:
        lines.append("No missing reference pages in this run. This does not establish answer correctness.")
    for row in failures:
        retrieved = ", ".join(f"{item['source']} p{item['page']}" for item in row.get("retrieved", []))
        lines.append(f"- `{row['strategy']}/{row['id']}`: {row.get('error') or 'not all reference pages retrieved'}; retrieved: {retrieved or 'none'}.")
    rank_misses = [row for row in report["rows"] if row["metrics"].get("mrr_at_4") not in (None, 0, 1)]
    if rank_misses:
        lines += ["", "### Relevant evidence not ranked first", ""]
        for row in rank_misses:
            lines.append(f"- `{row['strategy']}/{row['id']}`: first relevant page reciprocal rank = {row['metrics']['mrr_at_4']:.3f}. See JSON for ranked passages.")
    lines += ["", "## Reproduction metadata", "", "```json", json.dumps(report["metadata"], indent=2, ensure_ascii=False), "```", ""]
    lines[4:4] = ["", "The law is a fixed historical text, not legal advice or a claim about current law. Reference-page mismatches may need manual review when other passages also support an answer.",
                  "Offline ingestion bypasses the public API byte limit, but keeps its page/chunk limits; differences are recorded in metadata."]
    return "\n".join(lines)


def run(args):
    from langchain_runner import vectorstore
    from langchain_runner.chunking import CHUNKING_VERSION, CONTEXT_VERSION
    from langchain_runner.qa import answer_with_context
    dataset_root = Path(args.dataset_dir)
    corpus, dataset = load_dataset(dataset_root)
    cases = dataset["cases"]
    if args.case_ids:
        wanted = set(args.case_ids.split(","))
        if wanted - {case["id"] for case in cases}:
            raise ValueError("Unknown case IDs")
        cases = [case for case in cases if case["id"] in wanted]
    if args.mode == "qa" and not os.getenv("DEEPSEEK_API_KEY"):
        raise ValueError("QA mode requires DEEPSEEK_API_KEY")
    started = time.perf_counter()
    # 临时目录内真实入库；绝不连接日常应用的数据目录，也不受公开 API 配额影响。
    with tempfile.TemporaryDirectory(prefix="askmydocs-eval-") as temporary:
        original = vectorstore.PERSIST_DIRECTORY
        vectorstore.PERSIST_DIRECTORY = temporary
        vectorstore._open_store.cache_clear()
        try:
            documents, document_stats = {}, []
            for doc in corpus["documents"]:
                data = document_bytes(doc, dataset_root)
                stored = vectorstore.add_pdf_to_vectorstore(data, doc["filename"], "evaluation")
                documents[doc["id"]] = stored["id"]
                document_stats.append({"filename": doc["filename"], "sha256": hashlib.sha256(data).hexdigest(),
                    "bytes": len(data), "pages": doc.get("page_count", len(doc.get("pages", []))),
                    "chunks": stored["chunks"], "evaluation_chunk_limit": vectorstore.MAX_CHUNKS,
                    "page_map": doc.get("page_map"),
                    "exceeds_public_upload_bytes": len(data) > 10 * 1024 * 1024,
                    "exceeds_public_chunk_limit": stored["chunks"] > vectorstore.MAX_CHUNKS,
                    "source_url": doc.get("source_url")})
            # 初始化/入库不计入单题检索耗时；每个策略先预热一次。
            setup_seconds = time.perf_counter() - started
            for strategy in args.strategies:
                vectorstore.retrieve(cases[0].get("standalone_question", cases[0]["question"]), "evaluation", strategy=strategy)
            rows = []
            for case in cases:
                for strategy in args.strategies:
                    print(f"{strategy}: {case['id']}", flush=True)
                    row = {"id": case["id"], "category": case["category"], "strategy": strategy,
                           "question": case["question"], "answerable": case["answerable"], "expected": case["evidence"]}
                    selected = [documents[key] for key in case["document_ids"]]
                    start = time.perf_counter()
                    diagnostics = {}
                    try:
                        if args.mode == "retrieval":
                            question = case.get("standalone_question", case["question"])
                            docs = vectorstore.retrieve(question, "evaluation", selected, strategy=strategy)
                            row.update(search_question=question, retrieved=[{"source": doc.metadata["source"], "page": doc.metadata["page"]} for doc in docs])
                        else:
                            answer, sources = answer_with_context(case["question"], case["language"], "Formal", "evaluation", selected,
                                case.get("history"), retrieval_strategy=strategy, diagnostics=diagnostics)
                            row.update(diagnostics, answer=answer, sources=sources)
                    except Exception as exc:
                        # 不把异常原文写入共享报告，以免提供商错误中包含凭证或请求内容。
                        row.update(diagnostics, error=type(exc).__name__, error_status=getattr(exc, "status_code", None))
                    row["elapsed_seconds"] = time.perf_counter() - start
                    row["metrics"] = retrieval_metrics(case["evidence"], row.get("retrieved", []))
                    if row.get("error"):
                        # 失败在单独的错误计数中体现，不伪装成一次完成的质量测量。
                        row["metrics"] = {key: None for key in row["metrics"]}
                    if args.mode == "qa":
                        row["metrics"].update(answer_metrics(case, row.get("verified_answer", row.get("answer", "")), row.get("sources", []), row.get("error")))
                    rows.append(row)
        finally:
            vectorstore._open_store.cache_clear()
            vectorstore.PERSIST_DIRECTORY = original
    try:
        revision = subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip()
    except (OSError, subprocess.CalledProcessError):
        revision = "unknown"
    from importlib.metadata import version
    fingerprints = {name: hashlib.sha256((dataset_root / name).read_bytes()).hexdigest() for name in ("corpus.json", "cases.json")}
    # 记录评测用到的源码摘要，未提交的工作区也能精确识别实现版本。
    source_fingerprints = {str(path.relative_to(ROOT.parent)): hashlib.sha256(path.read_bytes()).hexdigest()
                           for folder in (ROOT.parent / "langchain_runner", ROOT)
                           for path in sorted(folder.glob("*.py"))}
    report = {"mode": args.mode, "created_at": datetime.now(timezone.utc).isoformat(),
              "metadata": {"git_revision": revision, "python": platform.python_version(),
                           "packages": {name: version(name) for name in ["chromadb", "langchain-community", "langchain-huggingface", "sentence-transformers", "pypdf", "pypdfium2", "pdfplumber"]},
                           "embedding_model": "intfloat/e5-small-v2", "model": "deepseek-chat" if args.mode == "qa" else None,
                           "k": 4, "hybrid_candidate_k": 20, "rrf_constant": 60,
                           "pipeline": {"chunking": CHUNKING_VERSION, "context": CONTEXT_VERSION, "context_neighbor_radius": 1,
                                        "max_evidence_chars": vectorstore.MAX_EVIDENCE_CHARS,
                                        "tables": "pdfplumber ruled/bordered tables as separate chunks",
                                        "follow_up": "at most one conditional second retrieval",
                                        "verification": "independent claims, exact quotes and number presence"},
                           "dataset_split": dataset["split"], "reference_review": dataset["review_status"],
                           "dataset_kind": corpus.get("kind", "real_pdf"), "documents": document_stats,
                           "dataset_sha256": fingerprints, "source_sha256": source_fingerprints,
                           "setup_seconds": setup_seconds, "timing": "warm index; excludes setup, includes Python retrieval overhead; sequential single trial"},
              "rows": rows, "summary": {strategy: summarize_rows([row for row in rows if row["strategy"] == strategy]) for strategy in args.strategies}}
    output = Path(args.output) if args.output else dataset_root / "reports" / args.mode
    output.parent.mkdir(parents=True, exist_ok=True)
    output.with_suffix(".json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n")
    output.with_suffix(".md").write_text(markdown(report))
    print(f"Reports: {output.with_suffix('.json')} and {output.with_suffix('.md')}")
    return 1 if any(row.get("error") for row in rows) else 0


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset-dir", default=str(DEFAULT_DATASET), help="Directory with corpus.json, cases.json and optional local PDF files")
    parser.add_argument("--mode", choices=["retrieval", "qa"], default="retrieval")
    parser.add_argument("--strategies", nargs="+", choices=["vector", "hybrid"], default=["hybrid"], help="Default: hybrid; vector is kept for reproducing the original baseline")
    parser.add_argument("--case-ids", help="Comma-separated subset, e.g. t01,h01,n01")
    parser.add_argument("--output", help="Report prefix; defaults to <dataset-dir>/reports/<mode>")
    args = parser.parse_args()
    if len(set(args.strategies)) != len(args.strategies):
        parser.error("Strategies must not contain duplicates")
    try:
        return run(args)
    except (ValueError, RuntimeError) as exc:
        parser.exit(2, f"Evaluation could not start: {type(exc).__name__}. Check dependencies, model cache, and configuration.\n")


if __name__ == "__main__":
    raise SystemExit(main())
