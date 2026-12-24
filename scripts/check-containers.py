"""Offline delivery smoke check, intended to run inside the backend container.

Uses a fresh Compose project and a fake provider key. No model or embedding calls.
"""
import json
import sqlite3
import urllib.request
from pathlib import Path


def request(path, method="GET"):
    with urllib.request.urlopen(urllib.request.Request("http://127.0.0.1:8000" + path, method=method)) as response:
        return response.read()


assert json.loads(request("/ready"))["status"] == "ready"
assert request("/samples/gdpr.pdf").startswith(b"%PDF-")
assert "token" in json.loads(request("/sessions", "POST"))
with sqlite3.connect("/data/sessions.sqlite3") as connection:
    assert connection.execute("SELECT COUNT(*) FROM sessions").fetchone()[0] >= 1
Path("/data/delivery-check.txt").write_text("isolated backup fixture")
print("Readiness, sample PDF and persistent session creation passed.")
