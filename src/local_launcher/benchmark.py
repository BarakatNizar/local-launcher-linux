from __future__ import annotations

import json
import subprocess
import time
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


def run_http_benchmark(url: str, model: str, prompt: str,
                       requests_count: int = 3, max_tokens: int = 64) -> dict:
    if not 1 <= requests_count <= 100:
        raise ValueError("Request count must be between 1 and 100.")
    started_at = datetime.now(timezone.utc).isoformat()
    samples = []
    base_url = url.rstrip("/")
    endpoint = (base_url + "/chat/completions") if base_url.endswith("/v1") else (base_url + "/v1/chat/completions")
    for index in range(requests_count):
        payload = {
            "model": model or "local-model",
            "messages": [{"role": "user", "content": prompt}],
            "max_tokens": max_tokens,
            "stream": False,
        }
        request = urllib.request.Request(
            endpoint, data=json.dumps(payload).encode("utf-8"),
            headers={"Content-Type": "application/json"}, method="POST",
        )
        start = time.perf_counter()
        with urllib.request.urlopen(request, timeout=300) as response:
            data = json.loads(response.read().decode("utf-8"))
        duration = time.perf_counter() - start
        usage = data.get("usage") or {}
        tokens = usage.get("completion_tokens")
        samples.append({
            "request": index + 1, "duration_seconds": duration,
            "completion_tokens": tokens,
            "tokens_per_second": tokens / duration if tokens and duration > 0 else None,
        })
    durations = sorted(item["duration_seconds"] for item in samples)
    return {
        "endpoint": endpoint, "samples": samples, "started_at": started_at,
        "ended_at": datetime.now(timezone.utc).isoformat(),
        "mean_latency_seconds": sum(durations) / len(durations),
        "min_latency_seconds": durations[0], "max_latency_seconds": durations[-1],
        "note": "Sequential non-streaming baseline; TTFT and concurrency are not measured.",
    }
