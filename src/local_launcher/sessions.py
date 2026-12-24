from __future__ import annotations

import os
import pty
import signal
import subprocess
import threading
import time
import urllib.request
from pathlib import Path
from typing import Callable


class ManagedSession:
    """Subprocess supervisor with PTY support for interactive CLI sessions."""

    def __init__(self, command: list[str], log_path: Path,
                 on_output: Callable[[str], None], on_state: Callable[[str], None],
                 on_exit: Callable[[int], None], interactive: bool = False,
                 health_url: str = ""):
        self.command = command
        self.log_path = log_path
        self.on_output = on_output
        self.on_state = on_state
        self.on_exit = on_exit
        self.interactive = interactive
        self.health_url = health_url
        self.process: subprocess.Popen | None = None
        self.master_fd: int | None = None
        self._stopping = False
        self._lock = threading.Lock()

    def start(self) -> int:
        self.log_path.parent.mkdir(parents=True, exist_ok=True)
        if self.interactive:
            master, slave = pty.openpty()
            self.master_fd = master
            self.process = subprocess.Popen(
                self.command, stdin=slave, stdout=slave, stderr=slave,
                start_new_session=True, close_fds=True,
            )
            os.close(slave)
        else:
            self.process = subprocess.Popen(
                self.command, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT, start_new_session=True, bufsize=0,
            )
        self.on_state("STARTING")
        if self.interactive:
            threading.Thread(target=self._pty_reader, daemon=True).start()
        else:
            threading.Thread(target=self._pipe_reader, daemon=True).start()
        threading.Thread(target=self._watch_process, daemon=True).start()
        if self.health_url:
            threading.Thread(target=self._watch_health, daemon=True).start()
        return self.process.pid

    def _write_log(self, text: str) -> None:
        with self._lock:
            with self.log_path.open("a", encoding="utf-8", errors="replace") as log:
                log.write(text)

    def _emit(self, data: bytes) -> None:
        text = data.decode("utf-8", errors="replace")
        self._write_log(text)
        self.on_output(text)

    def _pipe_reader(self) -> None:
        if not self.process or not self.process.stdout:
            return
        while True:
            chunk = self.process.stdout.read(4096)
            if not chunk:
                break
            self._emit(chunk)

    def _pty_reader(self) -> None:
        descriptor = self.master_fd
        if descriptor is None:
            return
        try:
            while True:
                try:
                    data = os.read(descriptor, 4096)
                    if not data:
                        break
                    self._emit(data)
                except OSError:
                    break
        finally:
            try:
                os.close(descriptor)
            except OSError:
                pass
            if self.master_fd == descriptor:
                self.master_fd = None

    def _watch_process(self) -> None:
        if not self.process:
            return
        code = self.process.wait()
        self.on_state("STOPPED" if self._stopping or code == 0 else "CRASHED")
        self.on_exit(code)

    def _watch_health(self) -> None:
        deadline = time.monotonic() + 300
        while self.process and self.process.poll() is None and time.monotonic() < deadline:
            try:
                request = urllib.request.Request(self.health_url, method="GET")
                with urllib.request.urlopen(request, timeout=2) as response:
                    if response.status == 200:
                        self.on_state("RUNNING")
                        return
            except OSError:
                pass
            time.sleep(1)
        if self.process and self.process.poll() is None and time.monotonic() >= deadline:
            self.on_state("STARTUP_TIMEOUT")

    def send_input(self, text: str) -> None:
        if not self.interactive or self.master_fd is None:
            raise RuntimeError("This session does not accept interactive input.")
        os.write(self.master_fd, text.encode("utf-8"))

    def stop(self, timeout: float = 8.0) -> None:
        if not self.process or self.process.poll() is not None:
            return
        self._stopping = True
        self.on_state("STOPPING")
        try:
            os.killpg(self.process.pid, signal.SIGTERM)
        except ProcessLookupError:
            return
        try:
            self.process.wait(timeout=timeout)
        except subprocess.TimeoutExpired:
            try:
                os.killpg(self.process.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
            self.process.wait(timeout=3)
