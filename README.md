# Local Launcher Linux

A native Linux desktop application for managing local llama.cpp runtimes, GGUF models, workspaces, configurations, inference sessions, monitoring, and benchmarks.

Version: 0.1.0  
Target: Kali Linux x86_64, Python 3.11+  
Status: Usable initial implementation; machine-specific and clean-install validation remains required.

## Implemented

- Native PySide6 desktop interface.
- User-local Python virtual environment; system Python is not modified.
- SQLite persistence for workspaces, model references, runtimes, profiles, sessions, events, and benchmark runs.
- GGUF header metadata inspection without loading model weights.
- Managed llama.cpp CPU and Vulkan source builds from a selected upstream ref.
- Discovery and registration of external llama-server, llama-cli, and llama-bench executables.
- Runtime help inspection, common configuration controls, and raw argument entry.
- llama-server process management with health polling and logs.
- Interactive llama-cli sessions using a Linux PTY.
- Native llama-bench invocation.
- Sequential OpenAI-compatible HTTP benchmark.
- Diagnostics, application events, and SQLite backup.

## Install on Kali

Install prerequisites using APT. The installer does not use sudo or install operating-system packages.

    sudo apt update
    sudo apt install python3 python3-venv python3-pip git cmake ninja-build build-essential

For Vulkan builds, also install Vulkan development headers/tools and a driver/ICD appropriate for your hardware:

    sudo apt install libvulkan-dev vulkan-tools

From the repository root:

    bash scripts/install.sh

Launch:

    ~/.local/bin/local-launcher

The installer creates an application-only environment at ~/.local/share/local-launcher-linux/venv. The application database, managed runtimes, and logs use user-level XDG directories.

To remove only the application environment and launcher:

    bash scripts/uninstall.sh

The database, logs, and managed runtime builds are preserved by the uninstaller.

## Development

    python3 -m venv .venv
    source .venv/bin/activate
    python -m pip install --upgrade pip
    python -m pip install -e '.[dev]'
    python -m local_launcher

Run tests:

    pytest

Run the repository check:

    bash scripts/check.sh

## First use

1. Open Runtime Manager.
2. Build a CPU runtime first.
3. Install Vulkan development headers and a working driver/ICD before attempting a Vulkan build.
4. Register an existing local GGUF file under Workspaces & Models.
5. Open Configuration Studio and select workspace, model, runtime, and server/CLI mode.
6. Review executable help and common controls. Use Additional arguments for other supported flags.
7. Validate and launch. Server sessions default to 127.0.0.1.
8. Use Sessions to inspect output, send input to an interactive CLI session, or stop a process.
9. Use Benchmark Lab for llama-bench or a sequential HTTP benchmark against a running server.

## Runtime build details

Managed runtimes are built from the official llama.cpp repository and recorded by source commit and backend. CPU and Vulkan builds have independent directories and can coexist. A failed build is retained for diagnostics and does not overwrite a working runtime.

The current upstream Vulkan build guide uses the GGML_VULKAN CMake option and requires Vulkan headers and loader development support. Requirements can change, so the build output is authoritative for the selected source commit.

## Known limitations of 0.1.0

- Configuration Studio provides common typed controls and raw arguments; it does not yet render every discovered flag as an individual typed control or expose every server API request field.
- Executable help is displayed, but it is not yet normalized into a complete typed capability registry.
- Runtime source builds are implemented, but CPU and Vulkan builds have not been executed on the project owner's Kali machine from this environment.
- Vulkan availability and actual offload depend on the local driver, loader, device, model, and memory.
- Full Prometheus/slot telemetry dashboards are not implemented.
- HTTP benchmarking is sequential and non-streaming; it does not measure TTFT, concurrency, or latency percentiles.
- Interactive CLI uses a PTY while the GUI is running; PTY reattachment after application termination is not implemented.
- Sharded model sets, MMProj/LoRA companion assets, full checksums, model downloading, credential vault, and runtime garbage collection are not implemented.
- The initial database schema exists; future schema updates must add versioned migrations.
- Further UX, accessibility, failure-state, and clean-machine testing is required.

See docs/IMPLEMENTATION_STATUS.md, docs/IMPLEMENTATION_ROADMAP.md, and AGENTS.md.
