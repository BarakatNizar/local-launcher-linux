# Implementation status — 0.1.0

This records code present in the repository. It does not imply validation on the project owner's Kali machine.

## Implemented in source

| Area | Current implementation |
|---|---|
| Packaging | pyproject, XDG-aware user-local venv installer with llama/build/Vulkan prerequisite diagnostics, launcher, data-preserving uninstaller |
| GUI | Dashboard, workspace create/rename/archive/restore, model registration/unlink, Runtime Manager, Configuration Studio with revision picker, Sessions with endpoint column, Benchmark Lab, Logs & Diagnostics |
| Persistence | SQLite schema v2, profile revision history, workspaces, models, runtimes, sessions, events, benchmarks, backup |
| Models | Single-file GGUF v2/v3 header inspection and reference registration |
| Runtime | CPU/Vulkan source build worker, common/tools/server CMake targets explicitly enabled, pinned source commit and submodule checkout, required server/CLI/bench executable validation, help/version smoke tests, Vulkan device probe, manifest, build logs, PATH and manual external registration |
| Capabilities | Conservative help parser; dynamically generated value/toggle controls; common typed fields; raw arguments |
| Server | Managed process, health polling, loopback default, on-demand /metrics, /slots, /proc process info, persisted telemetry snapshots with per-session history table |
| CLI | Managed PTY process, explicit advertised interactive flag, terminal output, text input, stop |
| Benchmark | Configurable llama-bench prompt/generation/repetition options; sequential non-streaming HTTP benchmark with managed-session persistence |
| Diagnostics | Runtime/system report, SQLite backup, application/runtime/session logs |
| Tests | Database/profile history/migration, GGUF header, capability parsing, runtime executable discovery, XDG paths, Prometheus parser; GitHub Actions |

## Not implemented or not verified

- No runtime source build has been executed on the project owner's Kali machine.
- No Vulkan build or actual GPU offload has been validated on the owner's hardware/driver.
- No clean-install, upgrade, or uninstall test has been performed on target Kali/Xfce.
- The help parser does not infer every option's semantic type, default, range, conflict, or dependency.
- Full llama-server API schema editor and request-time settings are not implemented.
- Continuous telemetry charts, GPU telemetry, and historical sampling are not implemented.
- HTTP benchmark does not yet measure streaming TTFT or concurrent load.
- PTY reattachment and process identity recovery after application restart are not implemented.
- Sharded GGUF/model companion asset management, full fingerprinting, and model downloading are not implemented.
- Credential-store integration and full API key UX are not implemented.
- Runtime deletion/garbage collection and guided rollback are not implemented.
- Full workspace archive/delete/rename UI and broad migration testing are not complete.

## Release posture

0.1.0 is a developer-testable initial application, not yet a production-ready v1. CI tests do not validate GPU drivers, model compatibility, llama.cpp compilation, or desktop integration.

## Required target-machine validation

1. Install APT prerequisites from README.
2. Run bash scripts/install.sh and launch ~/.local/bin/local-launcher.
3. Build and validate a CPU runtime; retain the build log.
4. Register a small compatible GGUF model.
5. Launch a server on 127.0.0.1 and verify /health and a completion request.
6. Test interactive CLI input/output/stop.
7. Run llama-bench and confirm persisted output.
8. Install Vulkan prerequisites, build the Vulkan runtime, list devices, and confirm real model offload.
9. Run pytest and bash scripts/check.sh.
10. Record the source commit, driver/device information, build logs, and failures here.
