# Project specification

**Product:** Local Launcher Linux  
**Specification baseline:** v1.0  
**Status:** 0.2.0 feature-complete beta implementation; target-machine release validation pending  
**Target platform:** Kali Linux, x86_64  
**Engine:** llama.cpp

## 1. Product purpose

Local Launcher Linux is a native desktop application that makes local llama.cpp inference environments easier to install, configure, execute, monitor, and benchmark.

It centralizes runtime installations, model file references, workspaces, launch profiles, execution sessions, telemetry, and historical results.

It is not a model host, model marketplace, cloud service, training platform, or general-purpose chat application.

## 2. Owner-approved decisions

The following decisions were explicitly selected by the project owner and are frozen for v1:

| ID | Decision |
|---|---|
| O-01 | The application manages its own llama.cpp runtime installations. |
| O-02 | The application supports server and CLI execution modes. The logical tools are llama-server and llama-cli. |
| O-03 | CPU is the required baseline backend; Vulkan is the initial GPU backend. |
| O-04 | The configuration interface opens in Advanced mode by default. |
| O-05 | Application persistence uses SQLite. |
| O-06 | The application has a graphical desktop interface. |
| O-07 | Python dependencies must be isolated from system Python. |
| O-08 | The initial target is Kali Linux x86_64. |

The application may discover an existing external llama.cpp installation and register it as an unmanaged runtime. Managed installation remains the primary lifecycle.

## 3. Target user and primary workflows

The primary user is a Linux user who has local GGUF models and wants to manage llama.cpp without manually reconstructing commands in a terminal.

### Workflow A — First installation

1. Install the desktop application into an isolated Python environment.
2. Run OS, architecture, Python, GUI, compiler, and storage diagnostics.
3. Install and validate a CPU llama.cpp runtime.
4. Optionally install and validate a Vulkan runtime.
5. Create the local SQLite database and default workspace.
6. Open the dashboard.

### Workflow B — Register a model

1. Select an existing GGUF file or sharded model set.
2. Inspect and validate paths.
3. Extract available metadata.
4. Assign a label, tags, and notes.
5. Register the model without moving or copying source files.
6. Link the global model record to one or more workspaces.

### Workflow C — Configure and launch a server

1. Select workspace, model, runtime, and server profile.
2. Review all supported startup parameters in the Advanced Configuration Studio.
3. Review generation defaults and request-time settings separately.
4. Validate model, backend, port, paths, and option compatibility.
5. Preview the argument vector and human-readable command.
6. Start the server and wait for health readiness.
7. Monitor status, logs, metrics, and resource usage.
8. Stop or retain the process according to the close behavior selected by the user.

### Workflow D — Run CLI

1. Select workspace, model, runtime, and CLI profile.
2. Configure prompt and CLI-specific options.
3. Start an interactive or one-shot CLI process.
4. Use a PTY for interactive mode.
5. Save input/output references, exit code, timings, and logs.

### Workflow E — Benchmark

1. Select model, runtime, backend, and benchmark suite.
2. Run native llama-bench tests and/or application-level server tests.
3. Capture exact environment and configuration snapshots.
4. Store raw output and normalized measurements.
5. Compare results only when relevant conditions are comparable.

## 4. Functional requirements

### Product and workspace

- FR-001: Create, rename, archive, restore, and delete workspaces.
- FR-002: Maintain one global model library.
- FR-003: Link a registered model to multiple workspaces without duplicating model files.
- FR-004: Persist workspace-specific model labels, notes, tags, and preferences.

### Models

- FR-010: Register GGUF files and supported multi-file model sets.
- FR-011: Register companion assets such as multimodal projectors and LoRA adapters.
- FR-012: Extract available GGUF metadata without loading the full model into inference memory.
- FR-013: Detect missing, inaccessible, changed, or duplicate assets.
- FR-014: Never move, rename, or copy original model assets during registration.

### Runtime

- FR-020: Install and manage multiple llama.cpp runtime versions.
- FR-021: Build and register CPU and Vulkan variants independently.
- FR-022: Record exact source commit, build options, compiler information, backend, and executable versions.
- FR-023: Validate executables and run smoke tests before marking a runtime Ready.
- FR-024: Preserve previous working runtimes when a new installation fails.
- FR-025: Discover and register external installations as unmanaged runtimes.

### Configuration

- FR-030: Discover the options actually supported by each runtime executable.
- FR-031: Present options by category with search and technical documentation.
- FR-032: Separate process-startup options from request-time generation settings.
- FR-033: Preserve unknown or unsupported stored options.
- FR-034: Support validated raw arguments without shell execution.
- FR-035: Save, duplicate, version, export, import, and compare profiles.
- FR-036: Save immutable configuration snapshots for every execution and benchmark.

### Execution

- FR-040: Start, monitor, stop, and inspect llama-server sessions.
- FR-041: Start interactive and one-shot llama-cli sessions.
- FR-042: Use a PTY for interactive CLI execution.
- FR-043: Detect port conflicts, startup failures, model-loading failures, crashes, and external termination.
- FR-044: Avoid blocking the GUI thread during process or network operations.
- FR-045: Verify process identity before resuming management or terminating a recorded process.

### Monitoring and benchmarking

- FR-050: Display server health and supported server metrics.
- FR-051: Record available CPU, memory, GPU, and process telemetry.
- FR-052: Integrate llama-bench.
- FR-053: Provide application-level HTTP server benchmarks.
- FR-054: Save raw output, normalized measurements, environment snapshots, and comparisons.
- FR-055: Indicate unavailable telemetry instead of presenting fabricated zero values.

### Persistence and diagnostics

- FR-060: Store structured application data in SQLite.
- FR-061: Store full process stdout/stderr in rotating per-session files.
- FR-062: Record application, installer, runtime, and execution events.
- FR-063: Support database backup and restore.
- FR-064: Provide a privacy-conscious system diagnostics export.

## 5. Non-functional requirements

- NFR-001: GUI interactions must remain responsive during builds, launches, benchmarks, and telemetry collection.
- NFR-002: All application Python dependencies must be isolated from system Python.
- NFR-003: The application must run CPU inference without Vulkan installed.
- NFR-004: Vulkan failure must not corrupt or disable the CPU runtime.
- NFR-005: Default server binding must be 127.0.0.1.
- NFR-006: Every execution must be reconstructable from its recorded runtime and configuration snapshots.
- NFR-007: Database schema changes must be migration-based.
- NFR-008: User model assets must not be destructively modified.
- NFR-009: Failures must produce actionable diagnostics.
- NFR-010: Runtime parameter support must be version-aware.

## 6. v1 exclusions

- CUDA, HIP, SYCL, Metal, OpenCL, and other non-Vulkan GPU backends.
- Remote execution or multi-machine orchestration.
- Cloud accounts, remote databases, or cloud inference.
- Docker as an application prerequisite.
- Automatic model downloading or a model marketplace.
- Fine-tuning, training, or model conversion.
- A dedicated conversational chat UI.
- Multi-user access control.

## 7. Platform interpretation

The initial reported environment is Kali Linux x86_64 with kernel release `7.0.12-2kali1` (reported build date 2026-06-18). The installer must independently detect distribution identity from `/etc/os-release`, kernel release from `uname -r`, and architecture from `uname -m`. The kernel string must not be treated as the Kali distribution version.

## 8. Definition of v1

The 0.2.0 beta implements the primary user workflows: isolated installation, managed CPU/Vulkan source builds, model/workspace records and asset references, executable-help-driven startup configuration, server and interactive/one-shot CLI execution, persisted telemetry, native and HTTP benchmarks, logs, and SQLite backup/restore.

The project is not a verified 1.0 release until the hardware- and distribution-dependent acceptance criteria in [TESTING_AND_ACCEPTANCE.md](TESTING_AND_ACCEPTANCE.md) pass on the target Kali installation. In particular, actual CPU inference, actual Vulkan offload, clean install/upgrade/uninstall, and Xfce integration require target-machine evidence.
