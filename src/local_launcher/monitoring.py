from __future__ import annotations

import re
import urllib.error
import urllib.request
from pathlib import Path


_PROMETHEUS_SAMPLE = re.compile(
    r"^([a-zA-Z_:][a-zA-Z0-9_:]*)(?:\{[^}]*\})?\s+([-+]?(?:\d+(?:\.\d*)?|\.\d+|Inf|NaN))"
)


def parse_prometheus(text: str) -> dict[str, float]:
    values: dict[str, float] = {}
    for line in text.splitlines():
        match = _PROMETHEUS_SAMPLE.match(line.strip())
        if match:
            try:
                values[match.group(1)] = float(match.group(2))
            except ValueError:
                continue
    return values


def read_process_info(pid: int | None) -> dict:
    if not pid or pid <= 0:
        return {"available": False, "reason": "No process ID recorded."}
    status = Path(f"/proc/{pid}/status")
    if not status.is_file():
        return {"available": False, "reason": "Process is no longer present in /proc."}
    result: dict[str, object] = {"available": True, "pid": pid}
    try:
        for line in status.read_text(encoding="utf-8", errors="replace").splitlines():
            key, _, value = line.partition(":")
            if key in {"VmRSS", "VmSize", "Threads"}:
                result[key] = value.strip()
    except OSError as exc:
        return {"available": False, "reason": str(exc)}
    return result


def fetch_server_metrics(host: str, port: int, pid: int | None = None) -> dict:
    if host == "0.0.0.0":
        host = "127.0.0.1"
    elif host == "::":
        host = "::1"
    if ":" in host and not host.startswith("["):
        host = f"[{host}]"
    base = f"http://{host}:{port}"
    result: dict[str, object] = {"base_url": base, "process": read_process_info(pid)}
    for endpoint in ("health", "metrics", "slots"):
        try:
            request = urllib.request.Request(f"{base}/{endpoint}", method="GET")
            with urllib.request.urlopen(request, timeout=2) as response:
                payload = response.read(2_000_000).decode("utf-8", errors="replace")
                result[endpoint] = payload
                result[f"{endpoint}_status"] = response.status
                if endpoint == "metrics":
                    result["parsed_metrics"] = parse_prometheus(payload)
        except (OSError, urllib.error.URLError, TimeoutError) as exc:
            result[endpoint] = ""
            result[f"{endpoint}_error"] = str(exc)
    return result
