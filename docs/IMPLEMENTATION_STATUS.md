# Implementation status — 0.2.0

This file records code present in the repository. It distinguishes automated coverage from hardware/target-machine verification.

## Implemented

| Area | Current implementation |
|---|---|
| Packaging | Kali/Linux x86_64 diagnostic installer; dedicated user-local venv; PySide6/Qt startup checks; launcher and data-preserving uninstall |
| GUI | Dashboard, workspaces/model library, runtime manager, advanced configuration studio, sessions, benchmark lab, logs/diagnostics |
| Persistence | SQLite schema v6; migrations; workspace-specific model metadata; model asset labels/metadata; immutable profile revisions; sessions, events, telemetry, benchmark history; backup and validated restore with pre-restore recovery copy |
| Models | GGUF header metadata; standard contiguous shard-set discovery and missing-shard validation; path references for shards/MMProj/LoRA/vocabulary/auxiliary assets; workspace label, notes and tags |
| Runtime | Isolated managed CPU/Vulkan source builds; pinned commit manifests; required server/CLI/bench binary checks; help/version smoke tests; CMake/Vulkan prerequisites; external discovery/registration; safe managed-runtime removal and external unregister |
| Capabilities | Per-executable --help discovery; searchable options; typed common controls; dynamically editable value/toggle parameters; raw argv editor; profile revisions and preview |
| Execution | llama-server with loopback default/readiness monitoring; interactive llama-cli PTY and one-shot prompt mode; stdout/stderr logs; session state history |
| Monitoring | Health, slots, Prometheus metrics, /proc status; automatic round-robin sampling for running server sessions; configurable sampling interval; persistent per-session history |
| Benchmarking | Native llama-bench; HTTP OpenAI-compatible requests; bounded concurrency; optional streaming TTFT; partial failures; usage-based token throughput; saved results for managed or explicitly selected external model association |
| Security | argv-only execution; no shell=True; network bind confirmation; secret-valued raw CLI flags blocked; managed-runtime deletion guarded by root containment; external model files never deleted |
| Tests | SQLite/profile/migration tests; GGUF header and shard tests; runtime path-safety tests; PTY/session tests; benchmark concurrency/streaming fixtures; offscreen GUI startup; GitHub Actions |

## Automated tests do not verify

- Actual source builds or inference on the owner's Kali machine.
- Actual Vulkan device discovery and real model layer offload on the owner's GPU/driver.
- Xfce desktop entry behavior, scaling, and accessibility on the target machine.
- Clean install/upgrade/uninstall on the target machine.
- Model compatibility and memory capacity for the owner's chosen GGUF files.

## Known limitations

- Parameter help text is authoritative for flag availability, but not every upstream option exposes a machine-readable type, default, range, dependency or conflict. Unknown flags remain visible/editable; the application does not invent semantic constraints.
- Request-time OpenAI API schema editing and server preset management are not a full separate subsystem yet.
- Process reattachment after application restart is not implemented. Existing database records are retained, but a stored PID is never trusted for signalling.
- GPU telemetry depends on available driver/device interfaces and may be reported unavailable.
- Credential-store integration is deferred; secret-valued parameters remain blocked rather than persisted in plaintext.
- Full model hashing/fingerprinting and automatic model download/conversion are not implemented.
- Benchmark run comparison charts, editable suites, CSV export and full p50/p90/p95/p99 comparison UI are not implemented. Individual request samples, mean/p95 latency, TTFT and usage-based aggregate throughput are persisted.
- Managed runtime updates install side-by-side. Deletion is supported after sessions using the runtime are stopped; automatic garbage collection is not.
- A failed build retains its failure directory and build log for diagnosis; cleanup of failed builds is manual.

## Release posture

0.2.0 is a feature-complete beta for target-machine validation, not a fully verified 1.0 release. The application is usable once installed and a compatible llama.cpp runtime/model are available. Runtime builds, real inference, GPU offload and desktop integration still require confirmation on the actual Kali system.

## Target-machine release checklist

1. Install the documented APT prerequisites.
2. Run bash scripts/install.sh and launch ~/.local/bin/local-launcher from Xfce.
3. Build a CPU runtime and save the build log.
4. Register a small GGUF model; test complete multi-shard registration if applicable.
5. Start a loopback server and verify /health, a completion request, telemetry polling and stop.
6. Test interactive CLI PTY input/output/stop and one-shot CLI prompt completion.
7. Run llama-bench and a streaming/concurrent HTTP benchmark; verify history records.
8. Build the Vulkan variant, list devices and confirm actual model offload.
9. Create a database backup, restore it, and verify the pre-restore recovery copy.
10. Run bash scripts/check.sh; test uninstall and confirm user data/model assets remain intact.
