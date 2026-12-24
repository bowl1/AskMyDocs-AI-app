import json

from .chains import get_chain
from .events import check_cancelled, OperationRejected
from .grounding import claim_text, describe_source, parse_claims, supported_claims, verification_payload
from .safety import Shield
from .vectorstore import session_docs

BATCH_SIZE = 8
MAX_CLAIMS = 8
# 每次核对的说法较少，避免逐字摘录过长导致输出被截断。
VERIFY_SIZE = 4
UNVERIFIED = "No summary statement could be verified against the documents. Try a smaller selection or ask a specific question."


def select_claims(groups):
    """各组轮流取一条，再按文档顺序排列。让模型做最后合并时，它会偏向文档开头，因此由代码保证覆盖。"""
    limit = max(MAX_CLAIMS, len(groups))
    ranked = sorted((rank, position) for position, group in enumerate(groups) for rank in range(len(group)))[:limit]
    return [groups[position][rank] for position, rank in sorted((position, rank) for rank, position in ranked)]


def summarize_docs(docs, language, style, on_event=None, cancel_event=None):
    """返回 (摘要, 来源)。只有通过原文、摘录和数字核对的说法才会发布。"""
    if not docs:
        return "I cannot find any documents to summarize.", []

    def step(name, payload, **status):
        check_cancelled(cancel_event)
        if on_event:
            on_event("status", {"phase": {"summary_map": "summarizing", "summary_reduce": "combining", "verify": "checking"}[name], **status})
        result = get_chain(name).invoke(payload).strip()
        check_cancelled(cancel_event)
        return result

    shield = Shield()
    # 按文档和入库顺序处理，确保每个文本块都进入 map 阶段，不做首尾抽样。
    docs = sorted(docs, key=lambda doc: (doc.metadata["document_id"], doc.metadata["chunk_order"]))
    evidence = {f"C{number}": shield.protect_doc(doc) for number, doc in enumerate(docs, 1)}
    summaries = []
    for index, (key, doc) in enumerate(evidence.items()):
        text = step("summary_map", {"chunk": doc.page_content, "language": language, "style": style}, current=index, total=len(docs))
        summaries.append({"text": text, "citation_ids": [key]})
    groups = []
    for start in range(0, len(summaries), BATCH_SIZE):
        batch = summaries[start:start + BATCH_SIZE]
        allowed = {key: evidence[key] for item in batch for key in item["citation_ids"]}
        raw = step("summary_reduce", {"summaries": json.dumps(batch, ensure_ascii=False), "language": language, "style": style})
        try:
            claims = parse_claims(raw, allowed)
        except (ValueError, KeyError, TypeError, AttributeError):
            # 单批输出格式错误时不猜测内容；其余批次仍可继续。
            claims = []
        groups.append([{"text": claim["text"], "citation_ids": list(dict.fromkeys(claim["citation_ids"]))} for claim in claims])
    selected = select_claims(groups)
    accepted = []
    for start in range(0, len(selected), VERIFY_SIZE):
        claims = selected[start:start + VERIFY_SIZE]
        raw = step("verify", {"question": "Summarize the documents.", "language": language,
                              "claims": verification_payload(claims, evidence)})
        try:
            passed, _ = supported_claims(claims, raw, evidence)
        except (ValueError, KeyError, TypeError, AttributeError):
            continue
        for number, claim in enumerate(passed, len(accepted)):
            if on_event:
                on_event("claim", {"text": shield.restore(claim_text(claim)),
                                   "sources": [describe_source(key, evidence[key], [(number, claim)], shield.restore)
                                               for key in claim["citation_ids"]]})
        accepted += passed
    if not accepted:
        return UNVERIFIED, []
    cited = dict.fromkeys(key for claim in accepted for key in claim["citation_ids"])
    return (shield.restore("\n".join(claim_text(claim) for claim in accepted)),
            [describe_source(key, evidence[key], list(enumerate(accepted)), shield.restore) for key in cited])


def summarize_all_docs(language, style, session_id, document_ids=None, on_event=None, cancel_event=None):
    """返回 (摘要, 覆盖的正文块数, 来源)。"""
    # 表格块重复了正文已有的内容，摘要只覆盖正文块，避免占用预算和重复概括。
    docs = [doc for doc in session_docs(session_id, document_ids) if doc.metadata.get("kind") != "table"]
    # 超出公开演示预算时明确拒绝；不能静默截断后仍声称覆盖全文。
    if len(docs) > 80:
        raise OperationRejected("Summary demo limit is 80 chunks. Select a smaller document or fewer documents.")
    reply, sources = summarize_docs(docs, language, style, on_event, cancel_event)
    return reply, len(docs), sources
