# Implementation status — 0.1.0

This file records implementation present in the repository and distinguishes code from behavior verified on a real Kali system.

## Implemented in source

| Area | Current implementation |
|---|---|
| Packaging | pyproject, user-local venv installer, launcher and data-preserving uninstaller |
| GUI | Dashboard, Workspaces & Models, Runtime Manager, Configuration Studio, Sessions, Benchmark Lab, Logs & Diagnostics |
| Persistence | SQLite schema initialization, default workspace, model/workspace associations, runtime/profile/session/event/benchmark records, backup |
| Models | Single-file GGUF header inspection and reference registration |
| Runtime | CPU/Vulkan source build worker, source ref resolution, manifest, executable discovery, PATH and manual external registration |
| Configuration | Common typed launch controls, executable help display, raw arguments, generated argv |
| Server | Managed subprocess, stdout log, health endpoint polling, start/stop, loopback default |
| CLI | Managed PTY process, terminal output, text input and stop |
| Benchmark | llama-bench runner and sequential non-streaming HTTP benchmark |
| Diagnostics | Basic system/runtime report, SQLite backup, application/runtime/session logs |
| Tests | Database, GGUF header, runtime executable discovery, XDG paths; GitHub Actions workflow |

## Not yet implemented or verified

- No owner-machine test has been run on Kali kernel 7.0.12-2kali1 x86_64.
- No CPU runtime build has been executed in the owner's environment.
- No Vulkan runtime build or actual GPU offload has been validated on the owner's device.
- No automated clean-install/upgrade/uninstall test has been performed on Kali.
- Parameter help is displayed but not yet transformed into a complete typed per-flag editor or full server API schema registry.
- Full server metrics/slot telemetry charts are not implemented.
- HTTP benchmarking is sequential and non-streaming only.
- PTY reattachment and process identity recovery after app restart are not implemented.
- Sharded GGUF/model companion asset management is incomplete.
- Secret credential vault and authentication controls are not implemented; sensitive flags are blocked from raw arguments.
- Runtime removal/garbage collection and full rollback UX are not implemented.
- GUI architecture and accessibility need further testing/refinement.

## Release posture

0.1.0 is suitable for developer testing and local evaluation. It must not be described as production-ready until the missing validation and functionality above is completed.

## Required validation on the target machine

1. Install the prerequisites documented in README.
2. Run bash scripts/install.sh.
3. Launch ~/.local/bin/local-launcher.
4. Build the CPU runtime and retain its build log.
5. Register a small compatible GGUF model.
6. Launch a server on 127.0.0.1 and verify health and API response.
7. Launch interactive CLI and verify input, output, and stop behavior.
8. Run llama-bench.
9. Install Vulkan prerequisites, build the Vulkan runtime, list devices, and validate model offload.
10. Run pytest and bash scripts/check.sh.
11. Record results and update this document with actual test evidence.
