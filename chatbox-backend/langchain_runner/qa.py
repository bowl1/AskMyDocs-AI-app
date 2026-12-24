import json
import time
from .chains import get_chain
from .events import check_cancelled
from .grounding import parse_claims, parse_json, parse_missing, supported_claims
from .retrieval import identity
from .vectorstore import retrieve, expand_context

REFUSAL = "I cannot find the answer in the provided documents."
NOT_FOUND = {"Chinese": "文档中未找到：", "Danish": "Ikke fundet i dokumenterne: "}


def _locations(docs):
    return [{"source": doc.metadata["source"], "page": doc.metadata["page"]} for doc in docs]


def _seen(windows):
    # 窗口合并了多个相邻块；补查时这些块都算看过。
    return {(doc.metadata.get("session_id"), doc.metadata["document_id"], order)
            for doc in windows for order in doc.metadata.get("chunk_orders", [doc.metadata["chunk_order"]])}


def answer_with_context(question, language, style, session_id, document_ids=None, history=None,
                        *, retrieval_strategy=None, diagnostics=None, on_event=None, cancel_event=None):
    # 诊断仅由离线评测传入；常规 API 不返回历史、检索轨迹或模型用量。
    from .usage import UsageCounter
    usage = UsageCounter() if diagnostics is not None else None
    trace = diagnostics if diagnostics is not None else {}
    options = {} if retrieval_strategy is None else {"strategy": retrieval_strategy}

    def emit(kind, payload):
        check_cancelled(cancel_event)
        if on_event is not None:
            on_event(kind, payload)

    def invoke(name, payload):
        check_cancelled(cancel_event)
        emit("status", {"phase": {"rewrite": "understanding", "qa": "drafting", "verify": "checking"}[name]})
        chain = get_chain(name)
        if usage is None:
            result = chain.invoke(payload).strip()
            check_cancelled(cancel_event)
            return result
        try:
            result = chain.invoke(payload, config={"callbacks": [usage]}).strip()
            check_cancelled(cancel_event)
            return result
        finally:
            diagnostics["usage"] = usage.snapshot()

    history_text = json.dumps(history or [], ensure_ascii=False)

    def answer_from(evidence, asked):
        """回答并逐条核验，返回 (通过核验的事实, 仍缺的部分, 核验记录)；输出无法核对时抛出 ValueError。"""
        context = json.dumps([{"id": key, "file": doc.metadata["source"],
                               "page": doc.metadata["page"], "text": doc.page_content}
                              for key, doc in evidence.items()], ensure_ascii=False)
        raw = invoke("qa", {"question": asked, "context": context,
                            "history": history_text, "language": language, "style": style})
        try:
            claims = parse_claims(raw, evidence)
            if not claims:
                return [], parse_missing(raw, "missing"), None
            # 同一证据只发送一次，避免多个论断重复携带长原文增加 token。
            cited_ids = list(dict.fromkeys(key for claim in claims for key in claim["citation_ids"]))
            verified = invoke("verify", {"question": asked, "language": language, "claims": json.dumps({"claims": [
                {"claim_index": index, "text": claim["text"], "citation_ids": claim["citation_ids"]}
                for index, claim in enumerate(claims)],
                "evidence": [{"citation_id": key, "text": evidence[key].page_content} for key in cited_ids]}, ensure_ascii=False)})
            # 编号只认用户原问题，不认模型自己写的缺漏描述。
            accepted, rejected = supported_claims(claims, verified, evidence, question)
            record = {"proposed": len(claims), "accepted": len(accepted), "claims": claims,
                      "verdicts": parse_json(verified)["verdicts"], "rejected": rejected}
            return accepted, parse_missing(verified, "unanswered"), record
        except (KeyError, TypeError, AttributeError) as exc:
            raise ValueError("Invalid model output") from exc

    search_question = question
    # 将依赖上文的追问补成独立检索问题，生成回答时仍保留用户的原始问法。
    if history:
        search_question = invoke("rewrite", {"question": question, "history": history_text})[:1000] or question
    started = time.perf_counter()
    emit("status", {"phase": "searching"})
    docs = retrieve(search_question, session_id, document_ids, **options)
    trace.update({"search_question": search_question, "retrieval_seconds": time.perf_counter() - started,
                  "retrieved": _locations(docs)})
    if not docs:
        return REFUSAL, []
    docs = expand_context(docs, session_id, document_ids)
    if not docs:
        return REFUSAL, []
    evidence = {f"C{i}": doc for i, doc in enumerate(docs, 1)}
    trace["expanded_evidence"] = [{**place, "chunk_orders": doc.metadata.get("chunk_orders", []), "chars": len(doc.page_content)}
                                  for place, doc in zip(_locations(docs), docs)]
    try:
        accepted, missing, trace["verification"] = answer_from(evidence, question)
    except ValueError:
        # 结构或支持摘录无法核对时拒答，不把未核验的输出返回给用户。
        trace["verification_error"] = "invalid_output"
        return REFUSAL, []
    if not accepted and not missing:
        missing = [{"part": question, "query": search_question}]

    def describe(key, catalog, numbered_claims):
        # claim 是论断在答案中的序号；界面据此只高亮支持所点论断的原文。
        doc = catalog[key]
        return {"id": key, "document_id": doc.metadata["document_id"], "page": doc.metadata["page"],
                "source": doc.metadata["source"], "paragraph": doc.metadata.get("paragraph"), "text": doc.page_content,
                "quotes": [{"claim": number, "text": quote["text"]} for number, claim in numbered_claims
                           for quote in claim["quotes"] if quote["citation_id"] == key]}

    def publish(claims, catalog, first=0):
        for number, claim in enumerate(claims, first):
            ids = list(dict.fromkeys(claim["citation_ids"]))
            emit("claim", {"text": claim["text"].strip() + " " + "".join(f"[{key}]" for key in ids),
                           "sources": [describe(key, catalog, [(number, claim)]) for key in ids]})

    # 只有通过核对的事实才进入流；后续补查完成后继续追加。
    publish(accepted, evidence)
    if missing:
        emit("status", {"phase": "searching_more"})
        # 只在有缺漏时补查，且最多一次；只看新片段，已核验的事实保留。
        found, seen = [], _seen(docs)
        for item in missing:
            fresh = retrieve(item["query"], session_id, document_ids, **options, exclude=frozenset(seen))
            # 两个缺漏时各取前 2 块，总量与首轮相同。
            fresh = fresh[:4 // len(missing)]
            seen |= {identity(doc) for doc in fresh}
            found += fresh
        extra = expand_context(found, session_id, document_ids) if found else []
        more = {f"C{i}": doc for i, doc in enumerate(extra, len(evidence) + 1)}
        trace["follow_up"] = {"missing": missing, "retrieved": _locations(found), "added_claims": 0}
        if more:
            asked = question if not accepted else (
                question + "\nThe rest is already answered. Answer ONLY these parts: " + "; ".join(item["part"] for item in missing))
            try:
                added, still_missing, trace["follow_up"]["verification"] = answer_from(more, asked)
                known = {claim["text"].strip() for claim in accepted}
                added = [claim for claim in added if claim["text"].strip() not in known]
                if added:
                    publish(added, more, len(accepted))
                    accepted, missing = accepted + added, still_missing
                    evidence.update(more)
                trace["follow_up"]["added_claims"] = len(added)
            except ValueError:
                # 补查输出无效时保留首轮已核验的事实，并照常说明缺漏。
                trace["follow_up"]["verification_error"] = "invalid_output"
    if not accepted:
        return REFUSAL, []

    answer = "\n".join(claim["text"].strip() + " " + "".join(f"[{key}]" for key in dict.fromkeys(claim["citation_ids"]))
                       for claim in accepted)
    # 缺漏说明不是核验过的事实；单独记录正文，避免评测把说明里的字词算作答案。
    trace["verified_answer"] = answer
    trace["unanswered"] = [item["part"] for item in missing]
    if missing:
        label = NOT_FOUND.get(language, "Not found in the documents: ")
        answer += "\n\n" + "\n".join(label + item["part"] for item in missing)
    # 保留首次引用顺序并去重，仅返回实际声明引用的证据及原文。
    citations = dict.fromkeys(key for claim in accepted for key in claim["citation_ids"])
    sources = [describe(key, evidence, list(enumerate(accepted))) for key in citations]
    return answer, sources
