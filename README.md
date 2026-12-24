# Local Launcher Linux

A native Linux desktop application for configuring, building, launching, and monitoring local llama.cpp runtimes.

**Application version:** 0.2.0  
**Target:** Kali Linux x86_64, Xfce first  
**Python:** 3.11+  
**State:** Feature-complete beta; target-machine CPU/Vulkan validation remains a release gate.

## What it does

- **Runtime Manager:** builds isolated, version-recorded CPU and Vulkan llama.cpp runtimes; discovers and registers external runtimes. Removing an external runtime only removes its registration.
- **Workspaces and model library:** multiple workspaces; global model registration; workspace-specific labels, notes, tags; GGUF metadata; complete contiguous shard-set validation; linked shard, multimodal projector, LoRA, vocabulary and auxiliary asset references.
- **Configuration Studio:** advanced mode by default; discovers options from the selected executable's actual --help; creates typed controls where possible and retains a raw-argument area for unclassified options; saves immutable profile revisions and previews argv before launch.
- **Execution:** llama-server and interactive llama-cli through a PTY and one-shot llama-cli prompts through a pipe; default server bind is 127.0.0.1; non-loopback binds require explicit confirmation; application-managed sessions are stopped on normal application close.
- **Monitoring:** health, slots, Prometheus metrics and Linux process information; automatic round-robin telemetry sampling with a configurable 5–60 second interval; history is saved in SQLite.
- **Benchmark Lab:** native llama-bench; sequential or concurrent OpenAI-compatible server tests; optional streaming with TTFT measurement; partial request failures remain visible; token throughput is calculated only when the server reports actual completion-token usage.
- **Persistence and diagnostics:** versioned SQLite migrations, profile history, sessions, events, telemetry, benchmark results, per-session logs, database backup/restore and a pre-restore recovery copy.

The application stores references to model assets. It does not copy, move, rename, or delete user model files.

## Install on Kali

The installer is user-local and does **not** run sudo, install APT packages, modify system Python packages, or use --break-system-packages.

Install the prerequisites yourself:

    sudo apt update
    sudo apt install --yes python3 python3-venv python3-pip git cmake ninja-build build-essential libegl1 libgl1 libopengl0 libxcb-cursor0 libxkbcommon-x11-0

For Vulkan runtime builds, install the Vulkan development package and diagnostic tools, plus a compatible GPU driver/ICD:

    sudo apt install --yes libvulkan-dev vulkan-tools

From the repository root:

    bash scripts/install.sh

Launch:

    ~/.local/bin/local-launcher

The installer diagnoses Python, the OS/architecture, Qt native libraries, existing llama-server/llama-cli/llama-bench, Git, CMake, Ninja, the C++ compiler, Vulkan headers/loader and vulkaninfo. Missing llama.cpp executables do not block installation because they can be built later in Runtime Manager.

The Python environment is installed at:

    ~/.local/share/local-launcher-linux/venv

The app uses XDG directories for its database, runtime builds, logs, cache and backups. Model assets remain wherever they already are.

To remove the application venv and launchers while preserving the database, logs, backups and managed runtimes:

    bash scripts/uninstall.sh

## First run

1. Open Runtime Manager and build a CPU runtime first. A build is marked Ready only after the required executables and help/version smoke checks pass.
2. Build a Vulkan runtime separately when the loader, development headers, ICD and device driver are installed. Selecting a Vulkan runtime defaults GPU layers to 99; you can change this.
3. Open Workspaces & Models, choose a workspace and register a GGUF file. A standard model-00001-of-000NN.gguf selection resolves all shards and rejects an incomplete set.
4. Use Manage selected model assets to add MMProj, LoRA, vocabulary, auxiliary or additional shard references. Use Edit workspace label, notes & tags to maintain workspace-specific metadata.
5. Open Configuration Studio, select workspace/model/runtime and server or CLI mode. Review discovered parameters, set advanced values, save a profile revision and preview the argument vector.
6. Validate and launch. Server sessions bind to loopback by default. For CLI, keep Interactive PTY session enabled for a terminal session, or disable it and enter a one-shot prompt. Use Sessions to inspect logs, send interactive CLI input, stop processes and inspect metrics.
7. Automatic monitoring is enabled by default and rotates through active server sessions. The interval can be changed in Sessions.
8. Use Benchmark Lab for native llama-bench or server HTTP tests. Select streaming to measure TTFT; increase concurrency to run load tests.
9. Use Logs & Diagnostics to inspect structured events and create or restore SQLite backups.

## Development

    python3 -m venv .venv
    source .venv/bin/activate
    python -m pip install --upgrade pip
    python -m pip install -e '.[dev]'
    python -m local_launcher

Run checks:

    bash scripts/check.sh

## Current boundaries and release checks

The repository includes automated tests for persistence/migrations, assets and model references, GGUF parsing/shard resolution, capability parsing, runtime path safety, process/PTY behavior, benchmark concurrency/stream timing and offscreen GUI startup.

These tests do not prove that the application has been installed or that llama.cpp has been built and run on your specific Kali machine.

Before calling the build a fully verified Kali release, complete these machine-dependent checks:

- Clean user-local install and application launch in Xfce.
- CPU runtime build, small-model server inference, CLI PTY input/output and native llama-bench.
- Vulkan runtime build, device enumeration and a real model offload test with your installed GPU driver/ICD.
- Upgrade from an earlier application database and backup/restore using an actual user database.
- Clean uninstall, confirming the database, backups, logs, managed runtimes and original model files remain untouched.

Known v1 exclusions or limitations:

- CUDA, HIP, SYCL, Metal and remote execution.
- Model downloads, conversion, training and marketplace features.
- Credential-store integration; secret-valued CLI parameters remain blocked rather than stored in plaintext.
- Automatic reattachment/management of processes launched before the current application process.
- GPU telemetry when no reliable driver-provided source is available.
- A full semantic schema for every upstream parameter: runtime help discovery is authoritative for flag availability, but its text does not always expose complete types, ranges, conflicts or defaults. Unknown settings remain available in the raw argument editor.
- Full benchmark-suite authoring, CSV comparison charts and percentile comparisons across runs; current HTTP reports per-request timing, aggregate latency, TTFT and usage-based throughput.

See docs/IMPLEMENTATION_STATUS.md, docs/ARCHITECTURE.md, docs/TESTING_AND_ACCEPTANCE.md, and docs/IMPLEMENTATION_ROADMAP.md.
