# Local Launcher Linux

A native Linux desktop application for managing local `llama.cpp` runtimes, GGUF models, workspaces, configurations, inference sessions, monitoring, and benchmarks.

**Project status:** Planning / specification  
**Specification baseline:** v1.0  
**Initial target:** Kali Linux, x86_64  
**Primary engine:** llama.cpp  
**No application implementation is included in this planning baseline.**

## Product goal

Make local AI inference easier to configure, launch, monitor, and benchmark without requiring users to manage every workflow manually from a terminal. The application is a management environment for local llama.cpp runtimes; it is not intended to be a general-purpose chat client.

## Approved v1 decisions

| Area | Decision |
|---|---|
| Runtime management | Application-managed llama.cpp installations; external installations may also be discovered |
| Execution modes | `llama-server` and `llama-cli` |
| Benchmarking | `llama-bench` plus application-level server benchmarks |
| Compute backends | CPU baseline and Vulkan |
| Configuration UX | Advanced interface by default |
| Persistence | SQLite |
| Desktop GUI | Native desktop GUI |
| Python dependencies | Isolated application environment; do not modify system Python |

## Specification documents

The documents below are the implementation contract for v1. Read them in this order:

1. [Project specification and scope](docs/SPECIFICATION.md)
2. [Architecture and module boundaries](docs/ARCHITECTURE.md)
3. [Decision records and assumptions](docs/DECISIONS.md)
4. [Data model and persistence](docs/DATA_MODEL.md)
5. [Runtime manager](docs/RUNTIME_MANAGER.md)
6. [Configuration engine](docs/CONFIGURATION_ENGINE.md)
7. [Execution manager](docs/EXECUTION_MANAGER.md)
8. [Benchmarking and monitoring](docs/BENCHMARKING_AND_MONITORING.md)
9. [Installation and packaging](docs/INSTALLATION_AND_PACKAGING.md)
10. [User interface specification](docs/USER_INTERFACE.md)
11. [Security and reliability](docs/SECURITY_AND_RELIABILITY.md)
12. [Testing and acceptance criteria](docs/TESTING_AND_ACCEPTANCE.md)
13. [Implementation roadmap](docs/IMPLEMENTATION_ROADMAP.md)

## Implementation rules

- Implement only after reviewing the specification and its decision statuses.
- Preserve the approved v1 scope unless the project owner explicitly changes it.
- Do not add cloud services, containers, remote execution, model downloading, training, or fine-tuning to v1.
- Keep GUI code separate from domain logic, persistence, and process execution.
- Do not install Python packages into system Python or use `--break-system-packages`.
- Never construct shell command strings from user input; invoke executables with argument arrays.
- Record the exact runtime, executable capability set, configuration snapshot, model identity, and environment for every execution.
- Update documentation and tests when an approved architectural decision changes.

## Current repository state

This repository contains planning documentation only. There is no application code, dependency manifest, installer, database, or runtime manager yet.
