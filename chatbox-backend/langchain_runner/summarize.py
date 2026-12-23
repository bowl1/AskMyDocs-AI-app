from .chains import get_chain
from .vectorstore import session_docs

BATCH_SIZE = 8


def summarize_docs(docs, language, style):
    if not docs:
        return "I cannot find any documents to summarize."
    docs = sorted(docs, key=lambda doc: (doc.metadata["document_id"], doc.metadata["chunk_order"]))
    summaries = [get_chain("summary_map").invoke({"chunk": doc.page_content, "language": language, "style": style}).strip()
                 for doc in docs]
    # Every chunk is covered; bounded batches prevent an unbounded reduce prompt.
    while True:
        summaries = [get_chain("summary_reduce").invoke({"summaries": "\n".join(summaries[i:i + BATCH_SIZE]),
                                                         "language": language, "style": style}).strip()
                     for i in range(0, len(summaries), BATCH_SIZE)]
        if len(summaries) == 1:
            return summaries[0]


def summarize_all_docs(language, style, session_id, document_ids=None):
    docs = session_docs(session_id, document_ids)
    if len(docs) > 80:
        raise ValueError("Summary demo limit is 80 chunks. Select a smaller document or fewer documents.")
    return summarize_docs(docs, language, style), len(docs)
