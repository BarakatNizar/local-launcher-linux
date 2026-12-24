# Local Launcher Linux

Native Linux desktop application for managing local llama.cpp runtimes, GGUF models, workspaces, configuration profiles, inference sessions, monitoring, and benchmarks.

Version: 0.1.0
Initial target: Kali Linux x86_64
Python: 3.11+
Status: Initial usable build for developer testing. Target-machine and GPU validation remains required.

## Implemented

- PySide6 desktop GUI: dashboard, workspaces/models, runtime manager, configuration studio, sessions, benchmark lab, logs/diagnostics.
- Isolated user-local Python virtual environment. The installer does not modify system Python or install OS packages.
- SQLite persistence: workspaces, model references, runtimes, configuration profiles and revisions, sessions, events, benchmark runs, and online backup. Workspaces can be renamed, archived, and restored; model links can be removed without deleting the global model registration or original file.
- GGUF v2/v3 metadata header inspection without loading model weights.
- Managed llama.cpp CPU and Vulkan source builds from an upstream ref, with source commit manifests and logs.
- PATH discovery and manual registration of external llama-server, llama-cli, and llama-bench executables.
- Runtime help parsing, editable rows for discovered flags, common typed controls, raw argument support, save/load profile revisions, and argument previews.
- Server process lifecycle, health polling, loopback default, port conflict precheck, on-demand /metrics, /slots, and /proc process diagnostics with SQLite-persisted telemetry snapshots and per-session monitoring history.
- Interactive CLI PTY sessions.
- Native llama-bench with configurable prompt/generation lengths and repetitions.
- Sequential non-streaming OpenAI-compatible HTTP benchmark, persisted when it matches a managed server session, with saved benchmark history in the GUI.
- Structured events, per-session logs, diagnostics, and SQLite backup.

## Install on Kali

Install system prerequisites yourself using APT. The installer never invokes sudo:

    sudo apt update
    sudo apt install python3 python3-venv python3-pip git cmake ninja-build build-essential libegl1 libgl1 libopengl0 libxcb-cursor0 libxkbcommon-x11-0

For Vulkan builds, also install Vulkan development files/tools and a compatible GPU driver/ICD:

    sudo apt install libvulkan-dev vulkan-tools

From the repository root:

    bash scripts/install.sh

Launch:

    ~/.local/bin/local-launcher

The installer first reports existing llama.cpp executables, compiler/build tools, Vulkan headers, loader, and vulkaninfo status. Missing llama.cpp is non-fatal because a managed runtime can be built later. It creates an isolated environment at ~/.local/share/local-launcher-linux/venv (or the configured XDG_DATA_HOME). Database and runtimes use user XDG data directories; logs use XDG state.

To remove only the application environment and launcher while preserving user database/logs/runtimes:

    bash scripts/uninstall.sh

## Development

    python3 -m venv .venv
    source .venv/bin/activate
    python -m pip install --upgrade pip
    python -m pip install -e '.[dev]'
    python -m local_launcher

Checks:

    pytest
    bash scripts/check.sh

## First use

1. Open Runtime Manager and build the CPU runtime first.
2. Install Vulkan development files and a working GPU driver/ICD before attempting a Vulkan build.
3. Register an existing GGUF file under Workspaces & Models.
4. Open Configuration Studio and select a workspace, model, runtime, and server/CLI mode.
5. Inspect discovered options, configure typed controls or additional arguments, and save a profile.
6. Preview arguments and validate/launch. Server sessions default to 127.0.0.1.
7. Use Sessions to see each server endpoint, inspect logs, send input to an interactive CLI, stop a process, or inspect server metrics.
8. Use Benchmark Lab for llama-bench or a sequential HTTP benchmark.

## Important limitations of 0.1.0

- Help parsing is conservative and does not yet build a complete semantic catalog of every parameter's valid values, dependencies, and defaults.
- Full server API request schema editing and request-time generation parameter application are not implemented.
- Monitoring is on-demand diagnostics, not a continuous telemetry/chart dashboard.
- HTTP benchmark is sequential and non-streaming; it does not measure TTFT or concurrent load.
- PTY reattachment and verified process recovery after application restart are not implemented.
- Sharded model sets, MMProj/LoRA assets, full model fingerprints, secure credential-store integration, model download, and runtime garbage collection are not implemented.
- CPU/Vulkan runtime builds and actual GPU offload have not been validated on the project owner's Kali machine.
- Clean install, upgrade/uninstall, Xfce integration, and accessibility still need target-machine testing.

See docs/IMPLEMENTATION_STATUS.md and docs/IMPLEMENTATION_ROADMAP.md.
