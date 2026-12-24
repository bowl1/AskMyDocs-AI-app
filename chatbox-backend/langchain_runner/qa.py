import json
import re
import time
from .chains import get_chain
from .vectorstore import retrieve, expand_context

REFUSAL = "I cannot find the answer in the provided documents."


def answer_with_context(question, language, style, session_id, document_ids=None, history=None,
                        *, retrieval_strategy=None, diagnostics=None):
    # 诊断仅由离线评测传入；常规 API 不返回历史、检索轨迹或模型用量。
    from .usage import UsageCounter
    usage = UsageCounter() if diagnostics is not None else None

    def invoke(name, payload):
        chain = get_chain(name)
        if usage is None:
            return chain.invoke(payload)
        try:
            return chain.invoke(payload, config={"callbacks": [usage]})
        finally:
            diagnostics["usage"] = usage.snapshot()
    history_text = json.dumps(history or [], ensure_ascii=False)
    search_question = question
    # 将依赖上文的追问补成独立检索问题，生成回答时仍保留用户的原始问法。
    if history:
        search_question = invoke("rewrite", {"question": question, "history": history_text}).strip()[:1000] or question
    started = time.perf_counter()
    docs = (retrieve(search_question, session_id, document_ids) if retrieval_strategy is None
            else retrieve(search_question, session_id, document_ids, strategy=retrieval_strategy))
    if diagnostics is not None:
        diagnostics.update({"search_question": search_question,
                            "retrieval_seconds": time.perf_counter() - started,
                            "retrieved": [{"source": doc.metadata["source"], "page": doc.metadata["page"]}
                                          for doc in docs]})
    if not docs:
        return REFUSAL, []
    docs = expand_context(docs, session_id, document_ids)
    if not docs:
        return REFUSAL, []
    if diagnostics is not None:
        diagnostics["expanded_evidence"] = [{"source": doc.metadata["source"], "page": doc.metadata["page"],
            "chunk_orders": doc.metadata.get("chunk_orders", []), "chars": len(doc.page_content)} for doc in docs]
    # C1 等是本次检索的临时引用标签，和向量库中持久化的文本块 ID 用途不同。
    evidence = {f"C{i}": doc for i, doc in enumerate(docs, 1)}
    # 页码来自入库元数据，与原文一起交给模型，避免要求模型猜测页码。
    context = json.dumps([{"id": key, "file": doc.metadata["source"],
                           "page": doc.metadata["page"], "text": doc.page_content}
                          for key, doc in evidence.items()], ensure_ascii=False)
    raw = invoke("qa", {"question": question, "context": context,
                                  "history": history_text, "language": language, "style": style}).strip()
    try:
        # 兼容模型为 JSON 添加的代码围栏；其他无法解析的输出统一拒答。
        if raw.startswith("```json") and raw.endswith("```"):
            raw = raw[7:-3].strip()
        result = json.loads(raw)
        answer, citations = result["answer"], result["citation_ids"]
        if not isinstance(answer, str) or not isinstance(citations, list):
            return REFUSAL, []
        # 只接受本次检索提供的证据；这验证来源存在，不验证答案是否被原文蕴含。
        if not citations or any(not isinstance(key, str) or key not in evidence for key in citations):
            return REFUSAL, []
        # 正文引用和结构化列表必须一致，避免正文出现未声明的引用。
        inline = set(re.findall(r"\[(C\d+)\]", answer))
        if inline != set(citations) or not answer.strip():
            return REFUSAL, []
    except (ValueError, KeyError, TypeError):
        return REFUSAL, []
    # 保留首次引用顺序并去重，仅返回实际声明引用的证据及原文。
    sources = [{"id": key, "document_id": evidence[key].metadata["document_id"],
                "page": evidence[key].metadata["page"], "source": evidence[key].metadata["source"],
                "paragraph": evidence[key].metadata.get("paragraph"), "text": evidence[key].page_content}
               for key in dict.fromkeys(citations)]
    return answer, sources
