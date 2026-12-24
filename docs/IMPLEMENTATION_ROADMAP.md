# Implementation roadmap and delivery status

## 1. Delivery decisions

The owner-approved v1 decisions are recorded in [DECISIONS.md](DECISIONS.md). The selected implementation baseline is Python 3.11+, PySide6/Qt 6, standard-library SQLite, XDG user directories, QThread workers, subprocess/PTY execution, and a user-local venv installer.

The repository now contains a 0.2.0 feature-complete beta. Do not equate implementation status with hardware validation.

## 2. Milestone status

| Milestone | Delivery | Status |
|---|---|---|
| M0 — Specification | Decisions, workflows, scope and release gates documented | Complete |
| M1 — Foundation | Package, Qt GUI, XDG paths, SQLite migrations, venv installer and diagnostics | Implemented; target install test pending |
| M2 — Runtime Manager | Managed CPU/Vulkan source builds, manifests, executable checks, external registration and guarded removal | Implemented; actual builds/device offload pending |
| M3 — Models and Workspaces | Workspace CRUD/archive/restore, model registry, GGUF metadata, shard discovery, linked assets, workspace labels/notes/tags | Implemented |
| M4 — Configuration | Per-executable help discovery, dynamic controls, advanced typed fields, raw arguments and immutable profile revisions | Implemented with semantic/API-schema limitations |
| M5 — Execution | Server sessions, readiness checks, interactive PTY and one-shot CLI, process logs and controlled shutdown | Implemented; restart reattachment deferred |
| M6 — Monitoring | Health/metrics/slots, /proc information, automatic sampling and persisted history | Implemented; hardware GPU telemetry and charting deferred |
| M7 — Benchmarking | Native llama-bench, HTTP requests, bounded concurrency, optional streaming TTFT and persisted results | Implemented; suites/comparison charts/CSV deferred |
| M8 — Hardening | Backup/restore, recovery copy, secret blocking, installer/uninstaller, tests and docs | Implemented for beta; clean Kali/Xfce and real inference verification pending |

## 3. Remaining release gates

The following cannot be established by hardware-independent CI and must be recorded on the target Kali x86_64 computer:

1. Fresh install and desktop launch from Xfce.
2. CPU runtime compilation and real inference with a compatible GGUF model.
3. Server readiness, completion request, telemetry and graceful stop.
4. Interactive PTY and one-shot CLI execution.
5. Native llama-bench and streaming/concurrent HTTP benchmark.
6. Vulkan build, physical device enumeration and actual model offload.
7. Upgrade of an existing database; backup/restore and pre-restore recovery copy.
8. Uninstall while confirming database, logs, backups, managed runtimes and model assets remain intact.

## 4. Engineering workflow for follow-up releases

1. Read the affected module specification and current implementation status.
2. Preserve migrations and backward compatibility.
3. Implement one cohesive change.
4. Add unit/integration tests and update failure-path documentation.
5. Run `bash scripts/check.sh` and GitHub Actions.
6. Verify hardware-dependent behavior on target systems.
7. Update implementation status only when supported by evidence.

Do not claim a hardware acceptance criterion passed because a button or UI page exists.
