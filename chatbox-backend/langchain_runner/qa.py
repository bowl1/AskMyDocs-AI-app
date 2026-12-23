import json
import re
from .chains import get_chain
from .vectorstore import retrieve

REFUSAL = "I cannot find the answer in the provided documents."


def answer_with_context(question, language, style, session_id, document_ids=None, history=None):
    history_text = json.dumps(history or [], ensure_ascii=False)
    search_question = question
    if history:
        search_question = get_chain("rewrite").invoke({"question": question, "history": history_text}).strip()[:1000] or question
    docs = retrieve(search_question, session_id, document_ids)
    if not docs:
        return REFUSAL, []
    evidence = {f"C{i}": doc for i, doc in enumerate(docs, 1)}
    context = json.dumps([{"id": key, "file": doc.metadata["source"],
                           "page": doc.metadata["page"], "text": doc.page_content}
                          for key, doc in evidence.items()], ensure_ascii=False)
    raw = get_chain("qa").invoke({"question": question, "context": context,
                                  "history": history_text, "language": language, "style": style}).strip()
    try:
        if raw.startswith("```json") and raw.endswith("```"):
            raw = raw[7:-3].strip()
        result = json.loads(raw)
        answer, citations = result["answer"], result["citation_ids"]
        if not isinstance(answer, str) or not isinstance(citations, list):
            return REFUSAL, []
        if not citations or any(not isinstance(key, str) or key not in evidence for key in citations):
            return REFUSAL, []
        inline = set(re.findall(r"\[(C\d+)\]", answer))
        if inline != set(citations) or not answer.strip():
            return REFUSAL, []
    except (ValueError, KeyError, TypeError):
        return REFUSAL, []
    sources = [{"id": key, "document_id": evidence[key].metadata["document_id"],
                "page": evidence[key].metadata["page"], "source": evidence[key].metadata["source"],
                "paragraph": evidence[key].metadata.get("paragraph"), "text": evidence[key].page_content}
               for key in dict.fromkeys(citations)]
    return answer, sources
