from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable

from .paths import AppPaths

UPSTREAM = "https://github.com/ggml-org/llama.cpp"
REF_PATTERN = re.compile(r"^[A-Za-z0-9._/-]{1,160}$")


def run_streamed(command: list[str], cwd: Path | None = None,
                 output: Callable[[str], None] | None = None) -> None:
    if output:
        output("$ " + " ".join(command))
    process = subprocess.Popen(
        command, cwd=cwd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
        text=True, encoding="utf-8", errors="replace", bufsize=1, start_new_session=True,
    )
    assert process.stdout is not None
    for line in process.stdout:
        if output:
            output(line.rstrip())
    code = process.wait()
    if code:
        raise RuntimeError(f"Command failed with exit code {code}: {command[0]}")


def tool_help(path: str) -> str:
    if not path or not Path(path).is_file():
        return ""
    try:
        result = subprocess.run([path, "--help"], capture_output=True, text=True,
                                timeout=20, check=False)
        return (result.stdout or "") + "\n" + (result.stderr or "")
    except (OSError, subprocess.TimeoutExpired):
        return ""


def tool_version(path: str) -> str:
    try:
        result = subprocess.run([path, "--version"], capture_output=True, text=True,
                                timeout=15, check=False)
        return (result.stdout or result.stderr).strip()[:500]
    except (OSError, subprocess.TimeoutExpired):
        return ""


def discover_external() -> list[dict]:
    found = []
    server = shutil.which("llama-server")
    cli = shutil.which("llama-cli")
    bench = shutil.which("llama-bench")
    if server or cli or bench:
        primary = server or cli or bench
        found.append({
            "name": "External PATH runtime", "backend": "unknown", "managed": False,
            "root_path": str(Path(primary).resolve().parent), "server_path": server or "",
            "cli_path": cli or "", "bench_path": bench or "", "version": tool_version(primary),
            "source_commit": "", "status": "READY", "manifest": {"origin": "PATH discovery"},
        })
    return found


class RuntimeBuilder:
    def __init__(self, paths: AppPaths):
        self.paths = paths

    def build(self, backend: str, source_ref: str = "master", jobs: int | None = None,
              output: Callable[[str], None] | None = None) -> dict:
        if backend not in {"cpu", "vulkan"}:
            raise ValueError("Backend must be cpu or vulkan.")
        if not REF_PATTERN.fullmatch(source_ref) or source_ref.startswith("-") or ".." in source_ref:
            raise ValueError("Use a simple branch, tag, or commit reference.")
        required_tools = ["git", "cmake", "ninja", "c++"]
        if backend == "vulkan":
            required_tools.append("python3")
        missing = [tool for tool in required_tools if not shutil.which(tool)]
        if missing:
            raise RuntimeError("Missing build tools: " + ", ".join(missing))
        cmake_output = subprocess.run(
            ["cmake", "--version"], capture_output=True, text=True, timeout=10, check=False
        )
        if cmake_output.returncode != 0:
            raise RuntimeError("Could not run cmake --version.")
        match = re.search(r"cmake version (\d+)\.(\d+)(?:\.(\d+))?", cmake_output.stdout or cmake_output.stderr)
        if not match:
            raise RuntimeError("Could not determine the installed CMake version.")
        cmake_version = tuple(int(part or 0) for part in match.groups())
        if backend == "vulkan" and cmake_version < (3, 22, 1):
            raise RuntimeError(
                "Vulkan builds require CMake 3.22.1 or newer for the upstream Shaderc build path."
            )
        vulkan_headers = (Path("/usr/include/vulkan/vulkan.h"), Path("/usr/include/x86_64-linux-gnu/vulkan/vulkan.h"))
        if backend == "vulkan" and not any(path.exists() for path in vulkan_headers):
            raise RuntimeError("Vulkan headers missing. Install libvulkan-dev with your package manager.")
        ident = str(uuid.uuid4())
        root = self.paths.runtimes / f"{backend}-{ident[:8]}"
        source, build = root / "source", root / "build"
        root.mkdir(parents=True, exist_ok=False)
        self.paths.logs.mkdir(parents=True, exist_ok=True)
        log_path = self.paths.logs / f"runtime-build-{ident}.log"

        def emit(message: str) -> None:
            with log_path.open("a", encoding="utf-8") as log:
                log.write(message + "\n")
            if output:
                output(message)

        try:
            emit(f"Runtime ID: {ident}")
            emit(f"Backend: {backend}")
            emit(f"Source ref: {source_ref}")
            source.mkdir(parents=True, exist_ok=False)
            run_streamed(["git", "-C", str(source), "init"], output=emit)
            run_streamed(["git", "-C", str(source), "remote", "add", "origin", UPSTREAM], output=emit)
            run_streamed(["git", "-C", str(source), "fetch", "--depth", "1", "origin", source_ref], output=emit)
            run_streamed(["git", "-C", str(source), "checkout", "--detach", "FETCH_HEAD"], output=emit)
            run_streamed(["git", "-C", str(source), "submodule", "update", "--init", "--recursive", "--depth", "1"], output=emit)
            commit = subprocess.check_output(
                ["git", "-C", str(source), "rev-parse", "HEAD"], text=True, timeout=10
            ).strip()
            cmake_args = [
                "cmake", "-S", str(source), "-B", str(build), "-G", "Ninja",
                "-DCMAKE_BUILD_TYPE=Release",
                f"-DGGML_VULKAN={'ON' if backend == 'vulkan' else 'OFF'}",
                "-DLLAMA_BUILD_COMMON=ON",
                "-DLLAMA_BUILD_TOOLS=ON",
                "-DLLAMA_BUILD_SERVER=ON",
                "-DLLAMA_BUILD_APP=OFF",
                "-DLLAMA_BUILD_TESTS=OFF",
                "-DLLAMA_BUILD_EXAMPLES=OFF",
            ]
            run_streamed(cmake_args, output=emit)
            parallel = jobs or max(1, min(4, os.cpu_count() or 2))
            run_streamed(["cmake", "--build", str(build), "--config", "Release",
                          "--parallel", str(parallel)], output=emit)
            server = self._find(build / "bin", "llama-server")
            cli = self._find(build / "bin", "llama-cli")
            bench = self._find(build / "bin", "llama-bench")
            if not server or not cli or not bench:
                missing_tools = [name for name, path in (("llama-server", server), ("llama-cli", cli), ("llama-bench", bench)) if not path]
                raise RuntimeError("Build finished but required tools are missing from build/bin: " + ", ".join(missing_tools))
            version = tool_version(server or cli)
            if not version:
                raise RuntimeError("Built runtime did not return version information.")
            for label, executable in (("server", server), ("cli", cli)):
                probe = subprocess.run([executable, "--help"], capture_output=True,
                                       text=True, timeout=20, check=False)
                if probe.returncode != 0 or not (probe.stdout or probe.stderr).strip():
                    raise RuntimeError(f"Built {label} executable failed its help smoke test.")
            device_probe = ""
            if backend == "vulkan":
                probe = subprocess.run([server, "--list-devices"], capture_output=True,
                                       text=True, timeout=30, check=False)
                device_probe = (probe.stdout or "") + (probe.stderr or "")
            manifest = {
                "schema_version": 1, "id": ident, "upstream": UPSTREAM,
                "source_ref": source_ref, "source_commit": commit, "backend": backend,
                "build_type": "Release", "cmake_options": cmake_args[5:],
                "server": server, "cli": cli, "bench": bench or "", "version": version,
                "vulkan_device_probe": device_probe,
                "build_log": str(log_path),
                "installed_at": datetime.now(timezone.utc).isoformat(),
            }
            (root / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
            return {
                "id": ident, "name": f"Managed {backend.upper()} {commit[:8]}",
                "backend": backend, "managed": True, "root_path": str(root),
                "server_path": server, "cli_path": cli, "bench_path": bench or "",
                "version": version, "source_commit": commit, "status": "READY",
                "manifest": manifest,
            }
        except Exception as exc:
            emit(f"FAILED: {exc}")
            (root / "FAILED.txt").write_text(str(exc), encoding="utf-8")
            raise

    def remove(self, runtime: dict) -> None:
        """Delete a managed runtime only when its resolved path is inside the runtimes root."""
        if not bool(runtime.get("managed")):
            raise ValueError(
                "External runtimes are unmanaged. They can be unregistered, but their files are never deleted."
            )
        raw_value = str(runtime.get("root_path") or "").strip()
        if not raw_value:
            raise ValueError("The runtime has no managed installation path.")
        raw_root = Path(raw_value).expanduser()
        if raw_root.is_symlink():
            raise ValueError("Refusing to delete a runtime root that is a symbolic link.")
        if not raw_root.exists():
            return
        target = raw_root.resolve(strict=True)
        managed_root = self.paths.runtimes.resolve()
        try:
            target.relative_to(managed_root)
        except ValueError as exc:
            raise ValueError("Refusing to delete any path outside the managed runtimes directory.") from exc
        if target == managed_root or not target.is_dir():
            raise ValueError("The runtime path is not a valid managed runtime directory.")
        shutil.rmtree(target)

    @staticmethod
    def _find(directory: Path, name: str) -> str:
        direct = directory / name
        if direct.is_file() and os.access(direct, os.X_OK):
            return str(direct.resolve())
        for match in (directory.rglob(name) if directory.exists() else []):
            if match.is_file() and os.access(match, os.X_OK):
                return str(match.resolve())
        return ""
