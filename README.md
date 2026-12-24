# Local Launcher Linux

A native Linux desktop application for managing local `llama.cpp` runtimes, GGUF models, workspaces, configurations, inference sessions, monitoring, and benchmarks.

**Project status:** Planning / specification  
**Specification baseline:** v1.0  
**Initial target:** Kali Linux x86_64  
**Primary engine:** llama.cpp  
**Repository currently contains planning artifacts only.**

## Product goal

Make local AI inference easier to configure, launch, monitor, and benchmark without requiring users to manage every workflow manually from a terminal. This is a local runtime-management application, not a general-purpose chat client.

## Approved v1 decisions

| Area | Decision |
|---|---|
| Runtime management | Application-managed llama.cpp installations; external installations may be discovered and registered |
| Execution modes | Server and CLI: `llama-server` and `llama-cli` logical capabilities |
| Benchmarking | `llama-bench` plus application-level server benchmarks |
| Compute backends | CPU baseline and Vulkan |
| Configuration UX | Advanced interface by default |
| Persistence | SQLite |
| Interface | Native desktop GUI |
| Python dependencies | Isolated application environment; never modify system Python |

## Specification documents

The following documents form the v1 implementation contract:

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
14. [Coding-agent implementation instructions](AGENTS.md)

## Implementation rules

- Implement only against the scope and acceptance criteria in these documents.
- Preserve owner-approved v1 decisions unless the project owner changes them.
- Treat choices marked Proposed or Open in [DECISIONS.md](docs/DECISIONS.md) as unresolved; do not silently promote them to approved decisions.
- Keep GUI code separate from domain logic, persistence, and process execution.
- Never install Python packages into system Python or use `--break-system-packages`.
- Never construct shell command strings from user input; invoke executables with argument arrays.
- Record the exact runtime, executable capabilities, model identity, configuration snapshot, and environment for every execution.
- Update documentation and tests whenever an approved decision changes.

## Current repository state

This repository contains planning documentation only. No application code, dependency manifest, installer, database, or runtime manager has been implemented.
