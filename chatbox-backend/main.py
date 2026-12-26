import logging
import shutil
import os
import secrets
import sqlite3
import time
from contextlib import contextmanager
from pathlib import Path
from threading import RLock
from typing import Literal

from fastapi import Depends, FastAPI, File, Header, HTTPException, Request, UploadFile
from fastapi.middleware.cors import CORSMiddleware
import streaming
from pydantic import BaseModel, Field
from starlette.concurrency import run_in_threadpool

from langchain_runner.qa import answer_with_context
from langchain_runner.safety import Language, Style
from langchain_runner.summarize import summarize_all_docs
from langchain_runner.vectorstore import (PERSIST_DIRECTORY, add_pdf_to_vectorstore,
    delete_document, delete_session, list_documents)

logger = logging.getLogger(__name__)
app = FastAPI()
app.add_middleware(CORSMiddleware, allow_origins=os.getenv("CORS_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173,http://localhost:4173").split(","),
                   allow_methods=["GET", "POST", "DELETE"], allow_headers=["Content-Type", "X-Session-Token"])
# 单进程内串行化 SQLite 操作和入库/删除；不能替代多进程或分布式锁。
lock = RLock()
store_lock = RLock()
MAX_BYTES = 10 * 1024 * 1024
TTL = 24 * 3600
# 全站每日付费额度（UTC 日）：提问计 1 次；摘要会逐块调用模型，按 10 次计。
DAILY_LIMIT = int(os.getenv("DAILY_LIMIT", "200"))
SUMMARY_UNITS = 10


@contextmanager
def database():
    Path(PERSIST_DIRECTORY).mkdir(parents=True, exist_ok=True)
    # 连接上下文正常退出时提交，抛异常时回滚；数据库与向量库共享持久化目录。
    with lock, sqlite3.connect(str(Path(PERSIST_DIRECTORY) / "sessions.sqlite3")) as conn:
        conn.execute("CREATE TABLE IF NOT EXISTS sessions (token TEXT PRIMARY KEY, expires REAL, requests INTEGER DEFAULT 0)")
        conn.execute("CREATE TABLE IF NOT EXISTS creation_limits (address TEXT PRIMARY KEY, window REAL, count INTEGER)")
        conn.execute("CREATE TABLE IF NOT EXISTS daily_usage (day TEXT PRIMARY KEY, units INTEGER)")
        yield conn


# 会话令牌是匿名访问凭证；不接受仅由客户端自行声明的会话 ID。
def current_session(x_session_token: str = Header(default="")):
    with database() as conn:
        row = conn.execute("SELECT expires FROM sessions WHERE token=?", (x_session_token,)).fetchone()
        if not row or row[0] <= time.time():
            raise HTTPException(401, "Session missing or expired. Start a new session.")
    return x_session_token


def charge(session_id, units=0):
    """扣减会话额度；units 是调用付费模型时占用的全站每日额度，上传不占用。"""
    with database() as conn:
        # 用条件 UPDATE 原子扣减额度，避免先读后写导致并发请求绕过配额。
        updated = conn.execute("UPDATE sessions SET requests=requests+1 WHERE token=? AND requests<30", (session_id,))
        if not updated.rowcount:
            raise HTTPException(429, "Daily session quota reached (30 operations).")
        if not units:
            return
        day = time.strftime("%Y-%m-%d", time.gmtime())
        conn.execute("INSERT OR IGNORE INTO daily_usage VALUES (?,0)", (day,))
        # 与会话额度在同一事务内：全站额度不足时抛出异常，会话扣减一并回滚。
        updated = conn.execute("UPDATE daily_usage SET units=units+? WHERE day=? AND units+?<=?",
                               (units, day, units, DAILY_LIMIT))
        if not updated.rowcount:
            raise HTTPException(429, "This demo has reached its daily limit. Please try again tomorrow.")


def validate_selection(session_id, document_ids):
    # 校验归属再执行业务操作，防止客户端传入其他会话的文档 ID。
    available = {doc["id"] for doc in list_documents(session_id)}
    if document_ids and not set(document_ids) <= available:
        raise HTTPException(404, "One or more selected documents are unavailable.")


class ChatMessage(BaseModel):
    role: Literal["user", "assistant"]
    content: str = Field(max_length=8000)


class SummaryRequest(BaseModel):
    style: Style = "Formal"
    language: Language = "English"
    document_ids: list[str] = Field(default_factory=list, max_length=5)


class RequestBody(SummaryRequest):
    intent: str = Field(min_length=1, max_length=2000)
    history: list[ChatMessage] = Field(default_factory=list, max_length=12)


@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/sessions")
def create_session(request: Request):
    now = time.time()
    address = request.client.host if request.client else "unknown"
    with database() as conn:
        # 地址由 uvicorn 确定：仅当连接来自 FORWARDED_ALLOW_IPS 中的代理时才采用转发头，客户端无法伪造。
        row = conn.execute("SELECT window,count FROM creation_limits WHERE address=?", (address,)).fetchone()
        if row and row[0] > now - 3600 and row[1] >= 10:
            raise HTTPException(429, "Too many new sessions. Try again later.")
        window, count = (row[0], row[1] + 1) if row and row[0] > now - 3600 else (now, 1)
        conn.execute("INSERT OR REPLACE INTO creation_limits VALUES (?,?,?)", (address, window, count))
        conn.execute("DELETE FROM creation_limits WHERE window < ?", (now - 3600,))
        # 过期访问由依赖立即拒绝；实际数据清理在创建新会话时触发，并非后台定时任务。
        expired = conn.execute("SELECT token FROM sessions WHERE expires<=?", (now,)).fetchall()
        for (old_token,) in expired:
            delete_session(old_token)
            conn.execute("DELETE FROM sessions WHERE token=?", (old_token,))
        token = secrets.token_urlsafe(32)
        conn.execute("INSERT INTO sessions(token,expires) VALUES (?,?)", (token, now + TTL))
    return {"token": token, "expires_at": now + TTL}


@app.get("/documents")
def documents(session_id: str = Depends(current_session)):
    return {"documents": list_documents(session_id)}


@app.post("/upload_pdf")
async def upload_pdf(file: UploadFile = File(...), session_id: str = Depends(current_session)):
    try:
        if not (file.filename or "").lower().endswith(".pdf"):
            raise HTTPException(400, "Choose a PDF file.")
        # 只多读一个字节即可检测超限，避免先把任意大小的文件全部载入内存。
        data = await file.read(MAX_BYTES + 1)
        if len(data) > MAX_BYTES:
            raise HTTPException(413, "Maximum PDF size is 10 MB.")
        if not data.startswith(b"%PDF-"):
            raise HTTPException(400, "Invalid PDF signature.")
        charge(session_id)
        def ingest():
            with store_lock:
                return add_pdf_to_vectorstore(data, Path(file.filename).name, session_id)
        # PDF 解析和 embedding 是同步工作，放在线程池中避免阻塞事件循环。
        result = await run_in_threadpool(ingest)
        return {"status": "ok", **result}
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc
    except HTTPException:
        raise
    except Exception:
        logger.exception("PDF ingestion failed")
        raise HTTPException(400, "PDF could not be processed. Check that it is readable and not corrupted.")
    finally:
        await file.close()


@app.delete("/documents/{document_id}")
def remove_document(document_id: str, session_id: str = Depends(current_session)):
    with store_lock:
        validate_selection(session_id, [document_id])
        delete_document(session_id, document_id)
    return {"status": "ok"}


# 同步路由由 FastAPI 放入线程池，模型调用不会直接阻塞异步事件循环。
@app.post("/write")
def generate_text(body: RequestBody, session_id: str = Depends(current_session)):
    if not body.intent.strip():
        raise HTTPException(400, "Please provide a question.")
    validate_selection(session_id, body.document_ids)
    charge(session_id, units=1)
    try:
        reply, sources = answer_with_context(body.intent, body.language, body.style, session_id,
            body.document_ids, [message.model_dump() for message in body.history])
        return {"reply": reply, "sources": sources}
    except Exception:
        logger.exception("Question answering failed")
        raise HTTPException(502, "Answer generation failed. Please try again.")


@app.post("/summarize")
def summarize(body: SummaryRequest, session_id: str = Depends(current_session)):
    validate_selection(session_id, body.document_ids)
    charge(session_id, units=SUMMARY_UNITS)
    try:
        reply, count, sources = summarize_all_docs(body.language, body.style, session_id, body.document_ids)
        return {"reply": reply, "sources": sources, "covered_chunks": count, "coverage": "all selected text chunks"}
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc
    except Exception:
        logger.exception("Summarization failed")
        raise HTTPException(502, "Summary generation failed. Please try again.")


@app.get("/ready")
def ready():
    # 不发付费模型请求，也不把密钥、路径或内部异常返回给外部。
    try:
        with database() as conn:
            conn.execute("SELECT 1").fetchone()
        configured = bool(os.getenv("DEEPSEEK_API_KEY"))
        storage_ok = shutil.disk_usage(PERSIST_DIRECTORY).free >= 50 * 1024 * 1024
    except Exception:
        raise HTTPException(503, "Storage is not ready.")
    if not configured or not storage_ok:
        raise HTTPException(503, "Service configuration or storage is not ready.")
    return {"status": "ready"}


async def stream_operation(request, body, session_id, operation, units):
    streaming.reserve(session_id)
    try:
        await run_in_threadpool(validate_selection, session_id, body.document_ids)
        charge(session_id, units)
    except BaseException:
        streaming.release(session_id)
        raise
    return streaming.response(request, session_id, operation)


@app.post("/write/stream")
async def write_stream(request: Request, body: RequestBody, session_id: str = Depends(current_session)):
    if not body.intent.strip():
        raise HTTPException(400, "Please provide a question.")
    def operation(emit, cancelled):
        reply, sources = answer_with_context(body.intent, body.language, body.style, session_id,
            body.document_ids, [message.model_dump() for message in body.history],
            on_event=emit, cancel_event=cancelled)
        return {"reply": reply, "sources": sources}
    return await stream_operation(request, body, session_id, operation, units=1)


@app.post("/summarize/stream")
async def summary_stream(request: Request, body: SummaryRequest, session_id: str = Depends(current_session)):
    def operation(emit, cancelled):
        reply, count, sources = summarize_all_docs(body.language, body.style, session_id, body.document_ids,
            on_event=emit, cancel_event=cancelled)
        return {"reply": reply, "sources": sources, "covered_chunks": count}
    return await stream_operation(request, body, session_id, operation, units=SUMMARY_UNITS)


@app.get("/samples/gdpr.pdf")
def sample_pdf():
    from fastapi.responses import FileResponse
    path = Path(__file__).parent / "evaluation/real/documents/gdpr-data-subject-rights-excerpt-en.pdf"
    if not path.is_file():
        raise HTTPException(404, "Sample document is unavailable.")
    return FileResponse(path, media_type="application/pdf", filename="gdpr-rights-sample.pdf",
                        content_disposition_type="inline")
