from __future__ import annotations

import concurrent.futures
import json
import math
import statistics
import subprocess
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable


def run_native(bench_executable: str, model_path: str, output_path: Path,
               repetitions: int = 3, prompt_tokens: int = 512,
               generation_tokens: int = 128,
               output: Callable[[str], None] | None = None) -> dict:
    if not bench_executable or not Path(bench_executable).is_file():
        raise RuntimeError("The selected runtime does not provide llama-bench.")
    if not Path(model_path).is_file():
        raise RuntimeError(f"Model file does not exist: {model_path}")
    if not 1 <= repetitions <= 100:
        raise ValueError("Repetitions must be between 1 and 100.")
    if not 1 <= prompt_tokens <= 100000 or not 1 <= generation_tokens <= 100000:
        raise ValueError("Prompt and generation lengths must be between 1 and 100000.")
    command = [bench_executable, "-m", model_path, "-p", str(prompt_tokens),
               "-n", str(generation_tokens), "-r", str(repetitions)]
    started = datetime.now(timezone.utc).isoformat()
    process = subprocess.Popen(command, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                               text=True, encoding="utf-8", errors="replace")
    lines = []
    assert process.stdout is not None
    for line in process.stdout:
        lines.append(line)
        if output:
            output(line.rstrip())
    code = process.wait()
    raw = "".join(lines)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(raw, encoding="utf-8")
    if code:
        raise RuntimeError(f"llama-bench exited with status {code}. See {output_path}")
    return {
        "command": command, "started_at": started,
        "ended_at": datetime.now(timezone.utc).isoformat(),
        "raw_output": raw, "output_path": str(output_path),
    }


def _percentile(values: list[float], percentile: float) -> float | None:
    if not values:
        return None
    ordered = sorted(values)
    index = max(0, min(len(ordered) - 1, math.ceil(percentile * len(ordered)) - 1))
    return ordered[index]


def _server_benchmark_request(endpoint: str, model: str, prompt: str,
                              max_tokens: int, streaming: bool, index: int) -> dict:
    payload = {
        "model": model or "local-model",
        "messages": [{"role": "user", "content": prompt}],
        "max_tokens": max_tokens,
        "stream": streaming,
    }
    if streaming:
        payload["stream_options"] = {"include_usage": True}
    request = urllib.request.Request(
        endpoint, data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"}, method="POST",
    )
    started = time.perf_counter()
    first_token_at: float | None = None
    completion_tokens: int | None = None
    completion_characters = 0
    stream_chunks = 0
    try:
        with urllib.request.urlopen(request, timeout=300) as response:
            if streaming:
                for raw_line in response:
                    line = raw_line.decode("utf-8", errors="replace").strip()
                    if not line.startswith("data:"):
                        continue
                    data = line[5:].strip()
                    if data == "[DONE]":
                        break
                    if not data:
                        continue
                    try:
                        chunk = json.loads(data)
                    except json.JSONDecodeError:
                        continue
                    usage = chunk.get("usage")
                    if isinstance(usage, dict) and isinstance(usage.get("completion_tokens"), int):
                        completion_tokens = usage["completion_tokens"]
                    choices = chunk.get("choices") or []
                    if choices:
                        delta = choices[0].get("delta") or {}
                        content = delta.get("content") or delta.get("reasoning_content") or ""
                        if content:
                            if first_token_at is None:
                                first_token_at = time.perf_counter()
                            completion_characters += len(str(content))
                            stream_chunks += 1
                elapsed = time.perf_counter() - started
                return {
                    "request": index, "success": True, "duration_seconds": elapsed,
                    "ttft_seconds": first_token_at - started if first_token_at is not None else None,
                    "completion_tokens": completion_tokens,
                    "completion_characters": completion_characters,
                    "stream_chunks": stream_chunks,
                }
            body = json.loads(response.read(4_000_000).decode("utf-8"))
            elapsed = time.perf_counter() - started
            usage = body.get("usage") or {}
            tokens = usage.get("completion_tokens")
            tokens = tokens if isinstance(tokens, int) and tokens >= 0 else None
            return {
                "request": index, "success": True, "duration_seconds": elapsed,
                "ttft_seconds": None, "completion_tokens": tokens,
                "tokens_per_second": tokens / elapsed if tokens is not None and elapsed > 0 else None,
            }
    except (OSError, urllib.error.URLError, TimeoutError, ValueError) as exc:
        return {
            "request": index, "success": False,
            "duration_seconds": time.perf_counter() - started,
            "ttft_seconds": None, "completion_tokens": None,
            "error_type": type(exc).__name__, "error": str(exc)[:1000],
        }


def run_http_benchmark(url: str, model: str, prompt: str,
                       requests_count: int = 3, max_tokens: int = 64,
                       concurrency: int = 1, streaming: bool = False) -> dict:
    parsed = urllib.parse.urlparse(url.strip())
    if parsed.scheme not in {"http", "https"} or not parsed.netloc:
        raise ValueError("Enter a valid http:// or https:// server URL.")
    if parsed.username or parsed.password:
        raise ValueError("Credentials must not be embedded in the benchmark URL.")
    if not 1 <= requests_count <= 100:
        raise ValueError("Request count must be between 1 and 100.")
    if not 1 <= max_tokens <= 4096:
        raise ValueError("Maximum output tokens must be between 1 and 4096.")
    if not 1 <= concurrency <= min(32, requests_count):
        raise ValueError(f"Concurrency must be between 1 and {min(32, requests_count)}.")

    base_url = url.rstrip("/")
    endpoint = (base_url + "/chat/completions") if base_url.endswith("/v1") else (base_url + "/v1/chat/completions")
    started_at = datetime.now(timezone.utc).isoformat()
    wall_start = time.perf_counter()
    with concurrent.futures.ThreadPoolExecutor(max_workers=concurrency) as executor:
        futures = [
            executor.submit(
                _server_benchmark_request, endpoint, model, prompt, max_tokens, streaming, index + 1
            )
            for index in range(requests_count)
        ]
        samples = [future.result() for future in concurrent.futures.as_completed(futures)]
    wall_seconds = time.perf_counter() - wall_start
    samples.sort(key=lambda item: item["request"])
    successful = [item for item in samples if item["success"]]
    failed = [item for item in samples if not item["success"]]
    latencies = [float(item["duration_seconds"]) for item in successful]
    ttfts = [float(item["ttft_seconds"]) for item in successful if item["ttft_seconds"] is not None]
    usage_tokens = [int(item["completion_tokens"]) for item in successful
                    if item["completion_tokens"] is not None]
    total_tokens = sum(usage_tokens) if usage_tokens else None
    return {
        "endpoint": endpoint, "samples": samples,
        "started_at": started_at, "ended_at": datetime.now(timezone.utc).isoformat(),
        "requests": requests_count, "successful_requests": len(successful),
        "failed_requests": len(failed), "concurrency": concurrency,
        "streaming": bool(streaming), "max_tokens": max_tokens,
        "wall_seconds": wall_seconds,
        "mean_latency_seconds": statistics.mean(latencies) if latencies else None,
        "p95_latency_seconds": _percentile(latencies, 0.95),
        "mean_ttft_seconds": statistics.mean(ttfts) if ttfts else None,
        "total_completion_tokens_reported": total_tokens,
        "aggregate_tokens_per_second": (
            total_tokens / wall_seconds if total_tokens is not None and wall_seconds > 0 else None
        ),
        "note": (
            "TTFT is measured from request dispatch to first non-empty streamed content. "
            "Token throughput is reported only when the server returns completion token usage; "
            "stream chunks and character counts are not treated as token counts."
        ),
    }
