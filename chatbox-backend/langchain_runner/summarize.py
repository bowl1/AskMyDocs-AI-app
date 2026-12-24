from .chains import get_chain
from .events import check_cancelled, OperationRejected
from .vectorstore import session_docs

BATCH_SIZE = 8


def summarize_docs(docs, language, style, on_event=None, cancel_event=None):
    if not docs:
        return "I cannot find any documents to summarize."
    # 按文档和入库顺序处理，确保每个文本块都进入 map 阶段，不做首尾抽样。
    docs = sorted(docs, key=lambda doc: (doc.metadata["document_id"], doc.metadata["chunk_order"]))
    summaries = []
    for index, doc in enumerate(docs):
        check_cancelled(cancel_event)
        if on_event:
            on_event("status", {"phase": "summarizing", "current": index, "total": len(docs)})
        summaries.append(get_chain("summary_map").invoke({"chunk": doc.page_content, "language": language, "style": style}).strip())
    check_cancelled(cancel_event)
    # 每批最多合并 8 份摘要，逐层缩减至一份，避免一次拼入全部中间结果。
    while True:
        reduced = []
        for i in range(0, len(summaries), BATCH_SIZE):
            check_cancelled(cancel_event)
            if on_event:
                on_event("status", {"phase": "combining"})
            reduced.append(get_chain("summary_reduce").invoke({"summaries": "\n".join(summaries[i:i + BATCH_SIZE]),
                            "language": language, "style": style}).strip())
        summaries = reduced
        check_cancelled(cancel_event)
        if len(summaries) == 1:
            return summaries[0]


def summarize_all_docs(language, style, session_id, document_ids=None, on_event=None, cancel_event=None):
    # 表格块重复了正文已有的内容，摘要只覆盖正文块，避免占用预算和重复概括。
    docs = [doc for doc in session_docs(session_id, document_ids) if doc.metadata.get("kind") != "table"]
    # 超出公开演示预算时明确拒绝；不能静默截断后仍声称覆盖全文。
    if len(docs) > 80:
        raise OperationRejected("Summary demo limit is 80 chunks. Select a smaller document or fewer documents.")
    return summarize_docs(docs, language, style, on_event, cancel_event), len(docs)
