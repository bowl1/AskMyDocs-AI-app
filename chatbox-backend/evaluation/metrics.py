"""可审查的确定性指标；短语匹配不等于语义正确性或事实核验。"""
import re
import unicodedata


def page_keys(items):
    return {(item["source"], int(item["page"])) for item in items}


def retrieval_metrics(expected, retrieved):
    gold = page_keys(expected)
    if not gold:
        return {"page_recall_at_4": None, "all_evidence_at_4": None, "mrr_at_4": None}
    found = page_keys(retrieved)
    first = next((1 / rank for rank, item in enumerate(retrieved, 1)
                  if (item["source"], int(item["page"])) in gold), 0.0)
    return {"page_recall_at_4": len(gold & found) / len(gold),
            "all_evidence_at_4": float(gold <= found), "mrr_at_4": first}


def normalize(text):
    text = unicodedata.normalize("NFKC", text).casefold()
    return " ".join(re.findall(r"\w+", text))


def phrase_match(answer, groups):
    # 每组是同一参考要点的可接受写法；组间必须全部出现，使用词边界避免 19 命中 219。
    if not groups:
        return None
    answer = " " + normalize(answer) + " "
    def contains(alias):
        value = normalize(alias)
        # 数字允许紧邻中文单位（49美元），但不能命中其他数字的一部分（219）。
        if re.fullmatch(r"[0-9]+(?: [0-9]+)*", value):
            return bool(re.search(r"(?<![0-9])" + re.escape(value) + r"(?![0-9])", answer))
        # 中文词语之间没有空格；仅对含中文的参考短语使用子串匹配。
        if re.search(r"[\u4e00-\u9fff]", value):
            return value in answer
        return " " + value + " " in answer
    return float(all(any(contains(alias) for alias in group) for group in groups))


def answer_metrics(case, answer, sources, error=None):
    if error:
        return {"reference_phrase_match": None, "citation_page_precision": None,
                "citation_page_recall": None, "correct_refusal": None, "false_refusal": None}
    refused = not sources
    gold, cited = page_keys(case["evidence"]), page_keys(sources)
    # 页码匹配只检查与人工参考证据页的一致性，不证明每条事实受引用原文支持。
    return {"reference_phrase_match": phrase_match(answer, case["reference_groups"]) if case["answerable"] else None,
            "citation_page_precision": len(gold & cited) / len(cited) if cited else None,
            "citation_page_recall": len(gold & cited) / len(gold) if gold else None,
            "correct_refusal": float(refused) if not case["answerable"] else None,
            "false_refusal": float(refused) if case["answerable"] else None}


def aggregate(rows):
    keys = sorted({key for row in rows for key in row["metrics"]})
    result = {}
    for key in keys:
        values = [row["metrics"][key] for row in rows if row["metrics"].get(key) is not None]
        result[key] = {"mean": sum(values) / len(values) if values else None, "count": len(values)}
    return result
