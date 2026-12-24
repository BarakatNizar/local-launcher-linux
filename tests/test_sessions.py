from __future__ import annotations

import sys
import threading
import time
from pathlib import Path

from local_launcher.sessions import ManagedSession


def test_pipe_session_captures_output_and_exit(tmp_path: Path) -> None:
    output: list[str] = []
    state: list[str] = []
    exited = threading.Event()
    code: list[int] = []
    session = ManagedSession(
        [sys.executable, "-c", "print('launcher-test-output')"],
        tmp_path / "pipe.log",
        output.append,
        state.append,
        lambda value: (code.append(value), exited.set()),
    )
    session.start()
    assert exited.wait(5)
    assert code == [0]
    assert "launcher-test-output" in "".join(output)
    assert "launcher-test-output" in (tmp_path / "pipe.log").read_text()
    assert "STARTING" in state


def test_interactive_pty_session_accepts_input(tmp_path: Path) -> None:
    output: list[str] = []
    state: list[str] = []
    exited = threading.Event()
    code: list[int] = []
    session = ManagedSession(
        [sys.executable, "-u", "-c",
         "import sys; print('READY', flush=True); value=sys.stdin.readline(); print('RECEIVED:'+value.strip(), flush=True)"],
        tmp_path / "pty.log",
        output.append,
        state.append,
        lambda value: (code.append(value), exited.set()),
        interactive=True,
    )
    session.start()
    deadline = time.monotonic() + 5
    while "READY" not in "".join(output) and time.monotonic() < deadline:
        time.sleep(0.02)
    assert "READY" in "".join(output)
    session.send_input("hello-pty\n")
    assert exited.wait(5)
    assert code == [0]
    assert "RECEIVED:hello-pty" in "".join(output)
