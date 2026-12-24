# Testing and acceptance criteria

## 1. Test layers

### Unit tests
Domain validation, state machines, profile revision rules, capability mapping, argument serialization, benchmark calculations, and comparability rules.

### Integration tests
SQLite repositories/migrations, filesystem manifests, runtime discovery, help parsing, command planning, process supervision, PTY adapter, server health adapter, and benchmark parsing.

### System tests
Real llama.cpp CPU runtime, real model load, CLI interaction, server API, benchmark execution, and optional Vulkan device tests.

### GUI tests
Navigation, form validation, configuration editing, non-blocking operations, log streaming, and failure dialogs.

### Installer tests
Fresh Kali user account, pre-existing dependencies, missing dependencies, offline/partial install, interrupted install, upgrade, uninstall, and rollback.

## 2. Required acceptance matrix

| Area | Acceptance criterion |
|---|---|
| Bootstrap | Application installs in an isolated Python environment and does not modify system Python packages |
| OS detection | Distribution, kernel, and architecture are reported independently |
| CPU runtime | A validated CPU runtime launches a compatible GGUF model |
| Vulkan runtime | A validated Vulkan runtime detects an eligible device and confirms offloading |
| Runtime coexistence | CPU and Vulkan variants can coexist for the same source commit |
| Runtime failure | Failed build/validation does not replace a Ready runtime |
| External runtime | External tools can be discovered and registered without the application modifying them |
| Model registry | GGUF assets register by reference; source files remain unchanged |
| Workspaces | Multiple workspaces persist independently |
| Profiles | Profiles can be revised; old revisions remain unchanged |
| Capability registry | Options exposed by the pinned executable are discovered or explicitly reported as unclassified |
| Unsupported options | Unsupported settings are preserved and never silently discarded |
| Argument builder | Expected argv tokens are produced without shell evaluation |
| Server | Server starts, becomes ready, exposes configured local URL, and stops cleanly |
| CLI | Interactive PTY and one-shot CLI both work |
| Process recovery | PID reuse cannot cause the application to signal an unrelated process |
| Monitoring | Health/process/server metrics are displayed only when available |
| Native benchmark | llama-bench output is saved and parsed with raw output retained |
| Server benchmark | TTFT, latency, throughput, failures, and concurrency are measured using documented definitions |
| Persistence | Sessions and benchmark records retain immutable snapshots |
| Logs | Application and process logs are searchable and rotated |
| Backup | Database can be backed up and restored into a clean location |
| Diagnostics | Export redacts secrets and excludes prompts/output unless explicitly selected |

## 3. Important negative tests

- invalid or unreadable GGUF path;
- incomplete model shards;
- missing MMProj/LoRA asset;
- model metadata parse failure;
- runtime binary deleted after registration;
- mismatched runtime manifest;
- missing shared library;
- unsupported CPU instruction set;
- Vulkan loader absent;
- Vulkan ICD invalid;
- no Vulkan device;
- Vulkan device cannot allocate required memory;
- port already occupied;
- unsupported option;
- conflicting options;
- raw argument with spaces/Unicode;
- server health timeout;
- model load failure;
- process crash;
- external process termination;
- stale/recycled PID;
- stdout/stderr flood;
- PTY resize and encoding;
- cancelled build;
- disk full during build or log write;
- SQLite locked/busy condition;
- interrupted database migration;
- backup restore failure.

## 4. Hardware-independent CI

Ordinary CI must not require a Vulkan-capable GPU or large GGUF model. Use fixture help output, fake executables, fake server endpoints, and mocked hardware probes.

Real CPU inference and Vulkan tests are opt-in system tests. Keep test model size small and document its license/source.

## 5. Completion gates

A feature is not complete when its screen renders. It is complete when:
- service behavior exists;
- persistence works where required;
- validation and error handling exist;
- tests pass;
- logs and diagnostics are available;
- relevant documentation is current;
- acceptance criteria are demonstrated.

## 6. Current automated coverage

The repository's hardware-independent suite covers:
- SQLite initialization, workspace/model/profile/session persistence and profile revision history;
- schema migration/backfill, model assets and workspace metadata isolation;
- database backup/restore, validation and pre-restore copy;
- GGUF header metadata and complete/incomplete shard sets;
- runtime executable discovery and managed-runtime deletion boundary checks;
- subprocess output capture and interactive PTY input;
- HTTP benchmark concurrency, streaming TTFT, reported-token handling and invalid-input rejection;
- offscreen PySide6 main-window construction.

CI does not build llama.cpp or require a Vulkan GPU. A green CI result is evidence for Python/unit/integration behavior, not proof of target-machine inference, system library compatibility, GPU offload or desktop packaging.

## 7. Release gate

Do not call v1 release-ready until every mandatory acceptance criterion passes on the target Kali x86_64 environment and a clean-install test has been recorded.
