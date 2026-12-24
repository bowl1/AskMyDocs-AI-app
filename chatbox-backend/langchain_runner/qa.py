import json
import time
from .chains import get_chain
from .events import check_cancelled
from .grounding import (claim_text, describe_source, parse_claims, parse_json, parse_missing,
                        supported_claims, verification_payload)
from .retrieval import identity
from .safety import BLOCKED, Shield, is_blocked
from .vectorstore import retrieve, expand_context

REFUSAL = "I cannot find the answer in the provided documents."
NOT_FOUND = {"Chinese": "文档中未找到：", "Danish": "Ikke fundet i dokumenterne: "}


def _locations(docs):
    return [{"source": doc.metadata["source"], "page": doc.metadata["page"]} for doc in docs]


def _seen(windows):
    # 窗口合并了多个相邻块；补查时这些块都算看过。
    return {(doc.metadata.get("session_id"), doc.metadata["document_id"], order)
            for doc in windows for order in doc.metadata.get("chunk_orders", [doc.metadata["chunk_order"]])}


def screen_question(invoke, question, standalone):
    return is_blocked(invoke("moderate", {"question": json.dumps(list(dict.fromkeys([question, standalone])), ensure_ascii=False)}))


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
        emit("status", {"phase": {"rewrite": "understanding", "moderate": "understanding", "qa": "drafting", "verify": "checking"}[name]})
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

    shield = Shield()
    # 模型只看到替换过的问题、历史和证据；检索在本机进行，使用还原后的原文。
    masked_question = shield.redact(question)
    history_text = json.dumps([{**message, "content": shield.protect(message["content"])} for message in history or []],
                              ensure_ascii=False)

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
            verified = invoke("verify", {"question": asked, "language": language,
                                         "claims": verification_payload(claims, evidence)})
            # 编号只认用户原问题，不认模型自己写的缺漏描述。
            accepted, rejected = supported_claims(claims, verified, evidence, masked_question)
            record = {"proposed": len(claims), "accepted": len(accepted), "claims": claims,
                      "verdicts": parse_json(verified)["verdicts"], "rejected": rejected}
            return accepted, parse_missing(verified, "unanswered"), record
        except (KeyError, TypeError, AttributeError) as exc:
            raise ValueError("Invalid model output") from exc

    search_question = question
    trace["guardrails"] = shield.snapshot()
    # 将依赖上文的追问补成独立检索问题，生成回答时仍保留用户的原始问法。
    if history:
        search_question = shield.restore(invoke("rewrite", {"question": masked_question, "history": history_text})[:1000]) or question
    # 同时审核改写后的问题，避免把有害请求拆到上文里绕过检查。
    try:
        blocked = screen_question(invoke, masked_question, shield.redact(search_question))
    except ValueError:
        trace["moderation_error"] = "invalid_output"
        return REFUSAL, []
    if blocked:
        trace["blocked"] = True
        return BLOCKED, []
    started = time.perf_counter()
    emit("status", {"phase": "searching"})
    docs = retrieve(search_question, session_id, document_ids, **options)
    trace.update({"search_question": search_question, "retrieval_seconds": time.perf_counter() - started,
                  "retrieved": _locations(docs)})
    if not docs:
        return REFUSAL, []
    docs = [shield.protect_doc(doc) for doc in expand_context(docs, session_id, document_ids)]
    trace["guardrails"] = shield.snapshot()
    if not docs:
        return REFUSAL, []
    evidence = {f"C{i}": doc for i, doc in enumerate(docs, 1)}
    trace["expanded_evidence"] = [{**place, "chunk_orders": doc.metadata.get("chunk_orders", []), "chars": len(doc.page_content)}
                                  for place, doc in zip(_locations(docs), docs)]
    try:
        accepted, missing, trace["verification"] = answer_from(evidence, masked_question)
    except ValueError:
        # 结构或支持摘录无法核对时拒答，不把未核验的输出返回给用户。
        trace["verification_error"] = "invalid_output"
        return REFUSAL, []
    if not accepted and not missing:
        missing = [{"part": masked_question, "query": search_question}]

    def publish(claims, catalog, first=0):
        for number, claim in enumerate(claims, first):
            emit("claim", {"text": shield.restore(claim_text(claim)),
                           "sources": [describe_source(key, catalog[key], [(number, claim)], shield.restore)
                                       for key in dict.fromkeys(claim["citation_ids"])]})

    # 只有通过核对的事实才进入流；后续补查完成后继续追加。
    publish(accepted, evidence)
    if missing:
        emit("status", {"phase": "searching_more"})
        # 只在有缺漏时补查，且最多一次；只看新片段，已核验的事实保留。
        found, seen = [], _seen(docs)
        for item in missing:
            fresh = retrieve(shield.restore(item["query"]), session_id, document_ids, **options, exclude=frozenset(seen))
            # 两个缺漏时各取前 2 块，总量与首轮相同。
            fresh = fresh[:4 // len(missing)]
            seen |= {identity(doc) for doc in fresh}
            found += fresh
        extra = [shield.protect_doc(doc) for doc in expand_context(found, session_id, document_ids)] if found else []
        trace["guardrails"] = shield.snapshot()
        more = {f"C{i}": doc for i, doc in enumerate(extra, len(evidence) + 1)}
        trace["follow_up"] = {"missing": missing, "retrieved": _locations(found), "added_claims": 0}
        if more:
            asked = masked_question if not accepted else (
                masked_question + "\nThe rest is already answered. Answer ONLY these parts: " + "; ".join(item["part"] for item in missing))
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

    answer = shield.restore("\n".join(claim_text(claim) for claim in accepted))
    # 缺漏说明不是核验过的事实；单独记录正文，避免评测把说明里的字词算作答案。
    trace["verified_answer"] = answer
    trace["unanswered"] = [shield.restore(item["part"]) for item in missing]
    if missing:
        label = NOT_FOUND.get(language, "Not found in the documents: ")
        answer += "\n\n" + "\n".join(label + part for part in trace["unanswered"])
    # 保留首次引用顺序并去重，仅返回实际声明引用的证据及原文。
    citations = dict.fromkeys(key for claim in accepted for key in claim["citation_ids"])
    sources = [describe_source(key, evidence[key], list(enumerate(accepted)), shield.restore) for key in citations]
    return answer, sources
