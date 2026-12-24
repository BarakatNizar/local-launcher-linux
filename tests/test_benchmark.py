from __future__ import annotations

import json
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from local_launcher.benchmark import run_http_benchmark


class _BenchmarkHandler(BaseHTTPRequestHandler):
    active = 0
    max_active = 0
    lock = threading.Lock()

    def log_message(self, format: str, *args) -> None:
        return

    def do_POST(self) -> None:
        length = int(self.headers.get("Content-Length", "0"))
        payload = json.loads(self.rfile.read(length))
        with type(self).lock:
            type(self).active += 1
            type(self).max_active = max(type(self).max_active, type(self).active)
        try:
            time.sleep(0.04)
            if payload.get("stream"):
                self.send_response(200)
                self.send_header("Content-Type", "text/event-stream")
                self.end_headers()
                for token in ("hello", " world"):
                    chunk = {"choices": [{"delta": {"content": token}}]}
                    self.wfile.write(f"data: {json.dumps(chunk)}\n\n".encode())
                    self.wfile.flush()
                    time.sleep(0.02)
                self.wfile.write(b"data: [DONE]\n\n")
                self.wfile.flush()
            else:
                body = json.dumps({
                    "choices": [{"message": {"content": "hello"}}],
                    "usage": {"completion_tokens": 2},
                }).encode()
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)
        finally:
            with type(self).lock:
                type(self).active -= 1


def _server():
    _BenchmarkHandler.active = 0
    _BenchmarkHandler.max_active = 0
    server = ThreadingHTTPServer(("127.0.0.1", 0), _BenchmarkHandler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server


def test_http_benchmark_reports_usage_and_concurrency() -> None:
    server = _server()
    try:
        url = f"http://127.0.0.1:{server.server_port}"
        result = run_http_benchmark(url, "test-model", "hello", 4, 8, 2, False)
        assert result["successful_requests"] == 4
        assert result["failed_requests"] == 0
        assert result["concurrency"] == 2
        assert result["aggregate_tokens_per_second"] is not None
        assert len(result["samples"]) == 4
        assert _BenchmarkHandler.max_active >= 2
    finally:
        server.shutdown()
        server.server_close()


def test_http_benchmark_streaming_measures_ttft_without_guessing_tokens() -> None:
    server = _server()
    try:
        url = f"http://127.0.0.1:{server.server_port}/v1"
        result = run_http_benchmark(url, "test-model", "hello", 2, 8, 2, True)
        assert result["successful_requests"] == 2
        assert result["streaming"] is True
        assert all(sample["ttft_seconds"] is not None for sample in result["samples"])
        assert result["aggregate_tokens_per_second"] is None
        assert all(sample["completion_tokens"] is None for sample in result["samples"])
    finally:
        server.shutdown()
        server.server_close()


def test_http_benchmark_rejects_credentials_and_invalid_concurrency() -> None:
    try:
        run_http_benchmark("http://user:pass@127.0.0.1:8080", "m", "p")
    except ValueError as exc:
        assert "Credentials" in str(exc)
    else:
        raise AssertionError("Credentials in URL should be rejected")

    try:
        run_http_benchmark("http://127.0.0.1:8080", "m", "p", 2, 8, 3)
    except ValueError as exc:
        assert "Concurrency" in str(exc)
    else:
        raise AssertionError("Concurrency exceeding request count should be rejected")
