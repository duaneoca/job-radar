"""SIGTERM must reach uvicorn, and uvicorn must finish what's running first.

The Dockerfile's start command is a shell running migrations and then uvicorn.
Without `exec` the shell stayed PID 1 and swallowed SIGTERM: every old pod sat
out its 180 s shutdown grace period and was killed (found 2026-12-16). These
run that exact command, with a small app in place of ours and no migrations."""

import json
import os
import signal
import socket
import subprocess
import sys
import threading
import time
import urllib.request
from pathlib import Path

import pytest

DOCKERFILE = Path(__file__).parents[1] / "Dockerfile"

APP = '''
import os, pathlib, time
from fastapi import BackgroundTasks, FastAPI
app = FastAPI()
def work(): time.sleep(2); pathlib.Path("background").write_text("done")
@app.get("/pid")
def pid(): return os.getpid()
@app.get("/slow")
def slow(): time.sleep(2); return "finished"
@app.post("/run", status_code=202)
def run(tasks: BackgroundTasks): tasks.add_task(work)
'''


def _get(port, path, method="GET"):
    req = urllib.request.Request(f"http://127.0.0.1:{port}{path}", method=method)
    with urllib.request.urlopen(req, timeout=10) as r:
        return json.loads(r.read() or "null")


@pytest.fixture
def server(tmp_path):
    """(process, port) for the image's own start command."""
    line = next(ln for ln in DOCKERFILE.read_text().splitlines() if ln.startswith("CMD "))
    shell, flag, script = json.loads(line.removeprefix("CMD "))
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    for old, new in (("alembic upgrade head", "true"), ("uvicorn ", f"'{sys.executable}' -m uvicorn "),
                     ("app.main:app", "probe:app"), ("--port 8000", f"--port {port}")):
        assert script.count(old) == 1, old
        script = script.replace(old, new)
    (tmp_path / "probe.py").write_text(APP)
    # Its own process group, so a failing run can't leave an orphan behind.
    proc = subprocess.Popen([shell, flag, script], cwd=tmp_path, start_new_session=True)
    try:
        for _ in range(100):
            try:
                _get(port, "/pid")
                break
            except OSError:
                time.sleep(0.1)
        yield proc, port
    finally:
        try:
            os.killpg(proc.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
        proc.wait()


def test_uvicorn_replaces_the_shell_and_stops_at_once_when_idle(server):
    proc, port = server
    assert _get(port, "/pid") == proc.pid       # else the shell is what gets the signal
    proc.send_signal(signal.SIGTERM)
    proc.wait(timeout=5)


def test_an_open_request_is_answered_first(server):
    proc, port = server
    got = []
    t = threading.Thread(target=lambda: got.append(_get(port, "/slow")))
    t.start()
    time.sleep(0.5)
    proc.send_signal(signal.SIGTERM)
    t.join(timeout=10)
    proc.wait(timeout=5)
    assert got == ["finished"]


def test_a_background_run_finishes_first(server, tmp_path):
    """Research and tailoring run after the response, as this does."""
    proc, port = server
    _get(port, "/run", "POST")
    assert not (tmp_path / "background").exists()
    proc.send_signal(signal.SIGTERM)
    proc.wait(timeout=10)
    assert (tmp_path / "background").read_text() == "done"
