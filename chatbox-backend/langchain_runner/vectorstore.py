"""Session-scoped PDF storage. Legacy vectors without a session are never queried."""
import hashlib
import os
import re
from functools import lru_cache
from io import BytesIO
from pathlib import Path

from langchain_core.documents import Document
from langchain_text_splitters import RecursiveCharacterTextSplitter
from pypdf import PdfReader

PERSIST_DIRECTORY = os.getenv("DATA_DIR", "./chroma_db")
MAX_PAGES = 100
MAX_CHUNKS = 400


@lru_cache(maxsize=1)
def get_store():
    from langchain_community.vectorstores import Chroma
    from langchain_huggingface import HuggingFaceEmbeddings
    Path(PERSIST_DIRECTORY).mkdir(parents=True, exist_ok=True)
    embedding = HuggingFaceEmbeddings(model_name="intfloat/e5-small-v2")
    return Chroma(persist_directory=PERSIST_DIRECTORY, embedding_function=embedding)


def scope(session_id, document_ids=None):
    conditions = [{"session_id": session_id}]
    if document_ids:
        conditions.append({"document_id": {"$in": document_ids}})
    return conditions[0] if len(conditions) == 1 else {"$and": conditions}


def session_docs(session_id, document_ids=None):
    raw = get_store().get(where=scope(session_id, document_ids), include=["documents", "metadatas"])
    return [Document(page_content=text, metadata={**meta, "chunk_id": chunk_id})
            for chunk_id, text, meta in zip(raw["ids"], raw["documents"], raw["metadatas"])]


def list_documents(session_id):
    grouped = {}
    for doc in session_docs(session_id):
        meta = doc.metadata
        item = grouped.setdefault(meta["document_id"], {"id": meta["document_id"], "name": meta["source"], "chunks": 0})
        item["chunks"] += 1
    return list(grouped.values())


def add_pdf_to_vectorstore(file_bytes, filename, session_id):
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
    splitter = RecursiveCharacterTextSplitter(chunk_size=800, chunk_overlap=100)
    texts, metadata, ids = [], [], []
    for page_number, page in enumerate(reader.pages, 1):
        text = page.extract_text() or ""
        for paragraph, content in enumerate(re.split(r"\n\s*\n", text), 1):
            for chunk in splitter.split_text(content):
                index = len(texts)
                texts.append(chunk)
                ids.append(f"{session_id}:{document_id}:{index}")
                metadata.append({"session_id": session_id, "document_id": document_id,
                                 "source": filename, "page": page_number,
                                 "paragraph": paragraph, "chunk_order": index})
                if len(texts) > MAX_CHUNKS:
                    raise ValueError(f"PDF exceeds the demo limit of {MAX_CHUNKS} text chunks.")
    if not texts:
        raise ValueError("No readable text found. Scanned PDFs require OCR and are not supported yet.")
    store = get_store()
    try:
        store.add_texts(texts=texts, metadatas=metadata, ids=ids)
    except Exception:
        store.delete(where=scope(session_id, [document_id]))
        raise
    return {"id": document_id, "name": filename, "chunks": len(texts), "duplicate": False}


def retrieve(question, session_id, document_ids=None):
    return get_store().similarity_search(question, k=4, filter=scope(session_id, document_ids))


def delete_document(session_id, document_id):
    get_store().delete(where=scope(session_id, [document_id]))


def delete_session(session_id):
    get_store().delete(where=scope(session_id))
