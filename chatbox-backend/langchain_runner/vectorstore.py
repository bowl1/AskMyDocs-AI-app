"""Session-scoped PDF storage. Legacy vectors without a session are never queried."""
import hashlib
import os
import re
from functools import lru_cache
from io import BytesIO
from pathlib import Path
from threading import Lock

from langchain_core.documents import Document
from pypdf import PdfReader
from .chunking import CHUNKING_VERSION, sentence_span, split_page
from .extraction import extract_pages
from .ocr import read_scanned_pages
from .safety import find_injections
from .tables import extract_tables

_open_lock = Lock()
PERSIST_DIRECTORY = os.getenv("DATA_DIR", "./chroma_db")
MAX_PAGES = 100
MAX_CHUNKS = 400


# 延迟加载 embedding 和本地 Chroma，避免导入模块就下载模型。
@lru_cache(maxsize=1)
def _open_store():
    from langchain_community.vectorstores import Chroma
    from langchain_huggingface import HuggingFaceEmbeddings
    Path(PERSIST_DIRECTORY).mkdir(parents=True, exist_ok=True)
    embedding = HuggingFaceEmbeddings(model_name="intfloat/e5-small-v2")
    return Chroma(persist_directory=PERSIST_DIRECTORY, embedding_function=embedding)


# lru_cache 不会合并并发的首次调用；并发初始化空目录会让 Chroma 报错，也会重复加载模型。
def get_store():
    with _open_lock:
        return _open_store()


def scope(session_id, document_ids=None):
    # 所有查询和删除必须包含会话条件；未指定文档时使用该会话的全部文档。
    conditions = [{"session_id": session_id}]
    if document_ids:
        conditions.append({"document_id": {"$in": document_ids}})
    return conditions[0] if len(conditions) == 1 else {"$and": conditions}


def session_docs(session_id, document_ids=None):
    # 文本、元数据与持久化 ID 一一对应，供列表和全文摘要共用。
    raw = get_store().get(where=scope(session_id, document_ids), include=["documents", "metadatas"])
    return [Document(page_content=text, metadata={**meta, "chunk_id": chunk_id})
            for chunk_id, text, meta in zip(raw["ids"], raw["documents"], raw["metadatas"])]


def list_documents(session_id):
    grouped = {}
    for doc in session_docs(session_id):
        meta = doc.metadata
        item = grouped.setdefault(meta["document_id"], {"id": meta["document_id"], "name": meta["source"], "chunks": 0, "flagged_pages": set(), "ocr_pages": set()})
        item["chunks"] += 1
        if meta.get("flagged"):
            item["flagged_pages"].add(meta["page"])
        if meta.get("ocr"):
            item["ocr_pages"].add(meta["page"])
    return [{**item, "flagged_pages": sorted(item["flagged_pages"]), "ocr_pages": sorted(item["ocr_pages"])} for item in grouped.values()]


def add_pdf_to_vectorstore(file_bytes, filename, session_id):
    # 内容相同即视为同一文档；去重范围仍限定在当前会话内。
    document_id = hashlib.sha256(file_bytes).hexdigest()
    existing = [d for d in list_documents(session_id) if d["id"] == document_id]
    if existing:
        return {**existing[0], "duplicate": True}
    if len(list_documents(session_id)) >= 5:
        raise ValueError("Maximum 5 documents per session. Delete a document first.")
    reader = PdfReader(BytesIO(file_bytes))
    if reader.is_encrypted:
        raise ValueError("Encrypted PDFs are not supported.")
    if len(reader.pages) > MAX_PAGES:
        raise ValueError(f"PDF must have at most {MAX_PAGES} pages.")
    texts, metadata, ids = [], [], []
    pages = extract_pages(file_bytes)
    # 扫描页用本机 OCR 补上文字，之后与普通页走同样的检查、切块和检索。
    scanned = read_scanned_pages(file_bytes, pages)
    pages = [scanned.get(number, text) for number, text in enumerate(pages, 1)]
    # 入库只做标记，供界面提醒；真正的移除在每次发给模型之前进行。
    flagged = {number for number, text in enumerate(pages, 1) if find_injections(text)}

    def add_chunk(chunk, page_number, paragraph, kind):
        index = len(texts)
        texts.append(chunk)
        # 会话前缀避免不同会话上传相同内容时覆盖彼此的向量记录。
        ids.append(f"{session_id}:{document_id}:{index}")
        metadata.append({"session_id": session_id, "document_id": document_id,
                         "source": filename, "page": page_number,
                         "paragraph": paragraph, "chunk_order": index, "kind": kind, "flagged": page_number in flagged,
                         "ocr": page_number in scanned,
                         "chunking_version": CHUNKING_VERSION})

    for page_number, text in enumerate(pages, 1):
        for paragraph, content in enumerate(re.split(r"\n\s*\n", text), 1):
            for chunk in split_page(content):
                add_chunk(chunk, page_number, paragraph, "text")
                if len(texts) > MAX_CHUNKS:
                    raise ValueError(f"PDF exceeds the demo limit of {MAX_CHUNKS} text chunks.")
    if not texts:
        raise ValueError("No readable text found. If this is a scan, it may be blank or too unclear to read.")
    # 表格另存为保留行列的独立块；正文块不变。它们是补充内容，达到上限时不因此拒绝整份文档。
    table_chunks = [(chunk, page) for page, chunks in extract_tables(file_bytes).items() for chunk in chunks]
    for chunk, page_number in table_chunks[:MAX_CHUNKS - len(texts)]:
        add_chunk(chunk, page_number, 0, "table")
    store = get_store()
    try:
        store.add_texts(texts=texts, metadatas=metadata, ids=ids)
    except Exception:
        # 入库可能部分成功；按会话和文档清理，避免重试时留下不完整索引。
        store.delete(where=scope(session_id, [document_id]))
        raise
    return {"id": document_id, "name": filename, "chunks": len(texts), "duplicate": False,
            "flagged_pages": sorted(flagged), "ocr_pages": sorted(scanned)}


def retrieve(question, session_id, document_ids=None, strategy=None, exclude=frozenset()):
    # 默认融合向量与 BM25；vector 保留用于复现原基线。exclude 供补查跳过已看过的块。
    strategy = strategy or os.getenv("RETRIEVAL_STRATEGY") or "hybrid"
    if strategy not in {"vector", "hybrid"}:
        raise ValueError("Unknown retrieval strategy")
    from .retrieval import bm25_rank, fuse_rankings, identity
    store = get_store()
    k = 4 + len(exclude)
    if strategy == "vector":
        found = store.similarity_search(question, k=k, filter=scope(session_id, document_ids))
        return [doc for doc in found if identity(doc) not in exclude][:4]
    # 两路检索都使用相同会话/文档范围，词法检索不能绕过数据隔离。
    dense = store.similarity_search(question, k=20, filter=scope(session_id, document_ids))
    lexical = bm25_rank(question, session_docs(session_id, document_ids), limit=20)
    return [doc for doc in fuse_rankings([dense, lexical], k=k) if identity(doc) not in exclude][:4]


def delete_document(session_id, document_id):
    get_store().delete(where=scope(session_id, [document_id]))


def delete_session(session_id):
    get_store().delete(where=scope(session_id))


MAX_EVIDENCE_CHARS = 18000
MAX_WINDOW_CHARS = 4500


def _join_chunks(parts):
    text = ""
    for part in parts:
        # 消除相邻块重复的句子/字符；旧索引的字符重叠也可被处理。
        overlap = next((size for size in range(min(len(text), len(part), 400), 19, -1)
                        if text.endswith(part[:size])), 0)
        text = text + ("\n" if text and not overlap else "") + part[overlap:]
    return text


def expand_context(anchors, session_id, document_ids=None):
    """同一会话、文档和页内补充相邻块；从不将不同页合并为单一页码引用。"""
    from .retrieval import identity
    scoped = session_docs(session_id, document_ids)
    tables = [doc for doc in scoped if doc.metadata.get("kind") == "table"]
    pages = {}
    for doc in scoped:
        if doc.metadata.get("kind") == "table":
            continue
        key = (doc.metadata["document_id"], doc.metadata["page"])
        pages.setdefault(key, []).append(doc)
    for docs in pages.values():
        docs.sort(key=lambda doc: doc.metadata["chunk_order"])
    windows, total = [], 0
    covered = set()
    for anchor in anchors:
        if anchor.metadata.get("kind") == "table":
            # 表格块自带表题和表头，不与正文相邻块拼接；仍须属于当前会话和文档范围。
            stored = next((doc for doc in tables if identity(doc) == identity(anchor)), None)
            if stored and identity(stored) not in covered and total + len(stored.page_content) <= MAX_EVIDENCE_CHARS:
                windows.append(Document(page_content=stored.page_content, metadata={**stored.metadata,
                    "chunk_orders": [stored.metadata["chunk_order"]]}))
                covered.add(identity(stored))
                total += len(stored.page_content)
            continue
        key = (anchor.metadata["document_id"], anchor.metadata["page"])
        page_docs = pages.get(key, [])
        position = next((index for index, doc in enumerate(page_docs)
                         if identity(doc) == identity(anchor)), None)
        # 已删除或不在当前范围的锚点不进入上下文，不能回退到未经范围校验的文本。
        if position is None or identity(anchor) in covered:
            continue
        selected = [page_docs[position]]
        for neighbor in (position - 1, position + 1):
            if 0 <= neighbor < len(page_docs):
                proposed = sorted([*selected, page_docs[neighbor]], key=lambda doc: doc.metadata["chunk_order"])
                if len(_join_chunks([doc.page_content for doc in proposed])) <= MAX_WINDOW_CHARS:
                    selected = proposed
        text = _join_chunks([doc.page_content for doc in selected])
        # 用同页完整文本寻找句子边界；最终只发送有长度上限的证据窗口。
        page_text = _join_chunks([doc.page_content for doc in page_docs])
        start = page_text.find(selected[0].page_content)
        last = page_text.find(selected[-1].page_content)
        if start >= 0 and last >= start:
            end = last + len(selected[-1].page_content)
            left, right = sentence_span(page_text, start, end, MAX_WINDOW_CHARS)
            if right - left <= MAX_WINDOW_CHARS:
                text = page_text[left:right]
        if total + len(text) > MAX_EVIDENCE_CHARS:
            continue
        windows.append(Document(page_content=text, metadata={**anchor.metadata,
            "chunk_orders": [doc.metadata["chunk_order"] for doc in selected]}))
        covered.update(identity(doc) for doc in selected)
        total += len(text)
    return windows
