import json
import time
from .chains import get_chain
from .vectorstore import retrieve, expand_context
from .grounding import parse_claims, parse_json, supported_claims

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
        claims = parse_claims(raw, evidence)
        if not claims:
            return REFUSAL, []
        # 同一证据只发送一次，避免多个论断重复携带长原文增加 token。
        cited_ids = list(dict.fromkeys(key for claim in claims for key in claim["citation_ids"]))
        verification_input = json.dumps({"claims": [
            {"claim_index": index, "text": claim["text"], "citation_ids": claim["citation_ids"]}
            for index, claim in enumerate(claims)],
            "evidence": [{"citation_id": key, "text": evidence[key].page_content} for key in cited_ids]}, ensure_ascii=False)
        verified = invoke("verify", {"claims": verification_input}).strip()
        accepted, rejected = supported_claims(claims, verified, evidence, question)
        if diagnostics is not None:
            diagnostics["verification"] = {"proposed": len(claims), "accepted": len(accepted),
                "claims": claims, "verdicts": parse_json(verified)["verdicts"], "rejected": rejected}
        if not accepted:
            return REFUSAL, []
    except (ValueError, KeyError, TypeError, AttributeError):
        # 结构或支持摘录无法核对时拒答，不把未核验的输出返回给用户。
        if diagnostics is not None:
            diagnostics["verification_error"] = "invalid_output"
        return REFUSAL, []
    answer = "\n".join(claim["text"].strip() + " " + "".join(f"[{key}]" for key in dict.fromkeys(claim["citation_ids"]))
                       for claim in accepted)
    citations = [key for claim in accepted for key in claim["citation_ids"]]
    # 保留首次引用顺序并去重，仅返回实际声明引用的证据及原文。
    sources = [{"id": key, "document_id": evidence[key].metadata["document_id"],
                "page": evidence[key].metadata["page"], "source": evidence[key].metadata["source"],
                "paragraph": evidence[key].metadata.get("paragraph"), "text": evidence[key].page_content}
               for key in dict.fromkeys(citations)]
    return answer, sources
