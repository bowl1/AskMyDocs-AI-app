"""有界线程执行同步模型链，SSE 只发布核对过的事实和状态。"""
import asyncio
import json
import logging
import time
from threading import BoundedSemaphore, Event, Lock, Thread

from fastapi import HTTPException
from starlette.responses import StreamingResponse
from langchain_runner.events import OperationCancelled, OperationRejected

logger = logging.getLogger(__name__)
_slots = BoundedSemaphore(4)
_lock = Lock()
_active = set()


def reserve(session_id):
    with _lock:
        if session_id in _active:
            raise HTTPException(409, "An operation is already running. Please wait before trying again.")
        if not _slots.acquire(blocking=False):
            raise HTTPException(503, "The service is busy. Please try again shortly.")
        _active.add(session_id)


def release(session_id):
    with _lock:
        _active.remove(session_id)
        _slots.release()


def response(request, session_id, operation, max_seconds=300):
    # 调用方在 reserve 后执行鉴权/扣费检查；开始响应前的异常由调用方 release。
    async def events():
        loop = asyncio.get_running_loop()
        queue = asyncio.Queue(maxsize=64)
        cancelled = Event()

        def enqueue(kind, payload):
            if cancelled.is_set():
                return
            def send():
                if not cancelled.is_set():
                    if queue.full():
                        cancelled.set()
                    else:
                        queue.put_nowait((kind, payload))
            try:
                loop.call_soon_threadsafe(send)
            except RuntimeError:
                cancelled.set()

        def worker():
            try:
                result = operation(enqueue, cancelled)
                if not cancelled.is_set():
                    enqueue("done", result)
            except OperationCancelled:
                pass
            except OperationRejected as exc:
                enqueue("error", {"message": str(exc)})
            except Exception:
                logger.exception("Streaming operation failed")
                enqueue("error", {"message": "The operation could not finish. Please try again."})
            finally:
                # 线程真正结束后才释放名额，断开连接不会绕过并发限制。
                release(session_id)

        Thread(target=worker, daemon=True).start()
        started = last_heartbeat = time.monotonic()
        try:
            while True:
                if await request.is_disconnected():
                    return
                if time.monotonic() - started > max_seconds:
                    yield 'event: error\ndata: {"message":"This operation took too long. Please try a smaller selection."}\n\n'
                    return
                try:
                    kind, payload = await asyncio.wait_for(queue.get(), timeout=1)
                except asyncio.TimeoutError:
                    if time.monotonic() - last_heartbeat >= 10:
                        yield ': keepalive\n\n'
                        last_heartbeat = time.monotonic()
                    continue
                yield f"event: {kind}\ndata: {json.dumps(payload, ensure_ascii=False)}\n\n"
                if kind in {"done", "error"}:
                    return
        finally:
            cancelled.set()

    return StreamingResponse(events(), media_type="text/event-stream", headers={
        "Cache-Control": "no-cache, no-transform", "X-Accel-Buffering": "no"})
