# Architecture and module boundaries

## 1. Implemented architecture

The current 0.2.0 implementation is a native PySide6 desktop application with a small, dependency-light Python core. It intentionally uses standard-library SQLite and process APIs; Python dependencies are isolated in the installation venv.

The current implementation modules are:

| Module | Responsibility |
|---|---|
| `app.py` | QApplication setup, paths/database initialization, top-level window startup |
| `ui.py` | Main window, navigation, configuration forms, dialogs, UI workers and workflow orchestration |
| `database.py` | SQLite schema, versioned migrations, repositories/query methods, session/event/benchmark/telemetry persistence, backup/restore |
| `paths.py` | XDG config/data/state/cache directory resolution |
| `runtime.py` | External executable discovery, help/version capture, managed source builds, manifests and safe removal |
| `capabilities.py` | Conservative executable help parser and flag metadata |
| `gguf.py` | Bounded GGUF metadata-header parsing and standard shard-set discovery |
| `sessions.py` | Subprocess supervision, process-group shutdown, log capture and interactive PTY |
| `monitoring.py` | Server health/metrics/slots requests and Linux /proc process data |
| `benchmark.py` | Native llama-bench invocation and concurrent/streaming OpenAI-compatible HTTP benchmark |

The GUI uses QThread workers for build, HTTP benchmark, native benchmark and metrics operations. Long-running llama.cpp tools are child processes supervised by `ManagedSession`; interactive CLI uses a PTY.

This is a pragmatic v1 modular architecture. UI workflow orchestration currently lives in `ui.py` and uses the database API directly. It does not issue inline SQL statements for normal CRUD operations. A later maintainability release may extract explicit application services and separate page modules; that refactor is not a prerequisite for the current beta workflows.

## 2. Runtime lifecycle

Managed CPU and Vulkan builds are separate directories beneath the XDG data runtime directory. Each build:
1. Validates the selected source ref.
2. Fetches the upstream repository and checks out a detached commit.
3. Records the resolved commit SHA.
4. Configures CMake with common/tools/server enabled and tests/examples/unified app disabled.
5. Builds the required `llama-server`, `llama-cli`, and `llama-bench` executables.
6. Runs version and help smoke checks.
7. Records a manifest and build log.
8. Registers the runtime in SQLite only after build validation succeeds.

Vulkan requires the Vulkan development files and an eligible driver/ICD. The current upstream Vulkan build path requires CMake 3.22.1 or newer and Python 3 for Shaderc. A successful Vulkan compile or device enumeration does not by itself prove actual model layer offload; that remains a system test.

External runtimes are registered as unmanaged. The application never deletes their binaries. Managed runtime removal rejects paths outside its own runtime root and is blocked while sessions reference the runtime.

## 3. Configuration and command construction

Capabilities are discovered independently from the selected `llama-server` or `llama-cli` executable. The parser extracts flags, aliases, whether a value is expected, and help text. The UI supplies typed common controls plus searchable dynamic controls for additional discovered flags. Unknown/unclassified flags remain available in the raw argument editor.

The app does not infer a valid enum, range, dependency, or default solely from descriptive help text. It preserves profile data and validates known constraints immediately before command construction.

Commands are always argument arrays passed directly to subprocess APIs. No shell is used. Server binding defaults to loopback; non-loopback binding requires a warning and explicit confirmation. Secret-valued flags are blocked until secure credential-store integration exists.

## 4. Persistence

SQLite uses foreign-key enforcement, a busy timeout, WAL mode and schema migrations. Version 6 introduces:
- model asset references;
- workspace-specific labels, notes and tags;
- asset labels and JSON metadata.

Profile revisions are immutable. Sessions retain their exact command/configuration snapshots. Telemetry and benchmark history are persisted as JSON documents alongside UTC timestamps and structured event records.

Backup uses SQLite's online backup API. Restore validates a temporary copy, preserves a pre-restore recovery database, replaces the active database and applies migrations. A newer-schema backup is rejected.

## 5. Process supervision

The supervisor starts commands with argument arrays and a new process session. Non-interactive processes use pipes; interactive CLI uses a PTY. Output is written to a per-session log and sent to the UI through Qt signals. Stop sends SIGTERM to the managed process group and escalates after a bounded timeout.

A PID from a previous application run is never treated as sufficient authority to send a signal. Full process/PTY reattachment is not implemented; session history and logs remain available after restart, but an interrupted application may leave a native process requiring manual inspection.

## 6. Monitoring and benchmarking

Server monitoring reads `/health`, `/metrics`, and `/slots` where available, plus fields from `/proc/<pid>/status`. Automatic telemetry sampling rotates across active server sessions and persists samples in SQLite. Unknown metrics remain unavailable rather than becoming zero.

The benchmark layer separates native llama-bench output from HTTP behavior. HTTP tests support bounded concurrency, optional SSE streaming, per-request timing, TTFT and usage-based token throughput. If a server does not report completion-token usage, throughput remains null rather than being estimated from characters or chunks.

## 7. Security and reliability boundaries

- No `shell=True`.
- No automatic sudo, APT, driver or kernel changes.
- No changes to system Python.
- Server default bind is `127.0.0.1`.
- Secret-valued CLI arguments are blocked.
- Original model files are never moved or deleted.
- External runtime files are never deleted.
- Managed runtime directory deletion is restricted to the resolved managed root.
- A database restore always preserves a pre-restore copy.

## 8. Deferred architectural work

The current release does not claim:
- full PTY reattachment or process identity reconciliation after restart;
- an OS credential-store integration;
- GPU telemetry on every driver;
- a complete semantic parameter catalog or request-time OpenAI API schema editor;
- benchmark comparison charts, CSV export, or benchmark-suite authoring;
- automatic runtime cache garbage collection.

These are explicit limitations rather than silently simulated features.
