"""Stream transport tests run offline and never call a paid provider."""
import asyncio
import json
import time
from threading import Event

import pytest
from fastapi import HTTPException
import streaming
from langchain_runner.events import OperationCancelled, check_cancelled


class Request:
    def __init__(self, disconnected=False):
        self.disconnected = disconnected

    async def is_disconnected(self):
        return self.disconnected


def wait_released(session):
    deadline = time.monotonic() + 2
    while time.monotonic() < deadline:
        with streaming._lock:
            if session not in streaming._active:
                return
        time.sleep(0.001)
    pytest.fail("Worker did not release its admission slot")


def collect(operation, session="transport-test", **options):
    async def run():
        streaming.reserve(session)
        response = streaming.response(Request(), session, operation, **options)
        return "".join([part async for part in response.body_iterator])
    return asyncio.run(run())


def test_ordered_utf8_events_and_release():
    def operation(emit, cancelled):
        emit("status", {"phase": "checking"})
        emit("claim", {"text": "已核对 [C1]", "sources": []})
        return {"reply": "已核对 [C1]", "sources": []}
    result = collect(operation)
    frames = [frame for frame in result.split("\n\n") if frame]
    assert [frame.splitlines()[0] for frame in frames] == ["event: status", "event: claim", "event: done"]
    assert json.loads(frames[1].split("data: ")[1])["text"] == "已核对 [C1]"
    assert "transport-test" not in streaming._active


def test_errors_do_not_expose_provider_details():
    def operation(emit, cancelled):
        raise RuntimeError("secret-provider-detail")
    result = collect(operation)
    assert "event: error" in result and "secret-provider-detail" not in result
    assert "transport-test" not in streaming._active


def test_concurrency_is_bounded_and_same_session_rejected():
    sessions = [f"capacity-{index}" for index in range(4)]
    try:
        for session in sessions:
            streaming.reserve(session)
        with pytest.raises(HTTPException) as duplicate:
            streaming.reserve(sessions[0])
        assert duplicate.value.status_code == 409
        with pytest.raises(HTTPException) as capacity:
            streaming.reserve("overflow")
        assert capacity.value.status_code == 503
    finally:
        for session in sessions:
            streaming.release(session)


def test_disconnect_signals_worker_and_worker_releases_slot():
    stopped = Event()
    def operation(emit, cancelled):
        try:
            assert cancelled.wait(2)
            check_cancelled(cancelled)
        except OperationCancelled:
            stopped.set()
            raise
    async def run():
        streaming.reserve("disconnect")
        response = streaming.response(Request(True), "disconnect", operation)
        assert [part async for part in response.body_iterator] == []
    asyncio.run(run())
    assert stopped.wait(2)
    wait_released("disconnect")


def test_deadline_reports_error_and_cancels_worker():
    stopped = Event()
    def operation(emit, cancelled):
        cancelled.wait(2)
        stopped.set()
    result = collect(operation, session="deadline", max_seconds=-1)
    assert "took too long" in result
    assert stopped.wait(2)
    wait_released("deadline")


def test_deliberate_limit_rejection_is_actionable():
    from langchain_runner.events import OperationRejected
    def operation(emit, cancelled):
        raise OperationRejected("Summary demo limit is 80 chunks. Select a smaller document or fewer documents.")
    assert "Select a smaller document" in collect(operation)
