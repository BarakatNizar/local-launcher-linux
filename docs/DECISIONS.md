# Decision records and implementation assumptions

This document separates owner-approved decisions from technical recommendations and unresolved questions. Agents must preserve these statuses.

## 1. Owner-approved decisions

| ID | Decision | Status |
|---|---|---|
| ADR-001 | Application manages llama.cpp runtime installations. | Approved |
| ADR-002 | Server and CLI are the supported execution modes. | Approved |
| ADR-003 | CPU baseline and Vulkan GPU backend are the v1 compute targets. | Approved |
| ADR-004 | Configuration Studio opens in Advanced mode. | Approved |
| ADR-005 | SQLite is the application database. | Approved |
| ADR-006 | The product is a desktop GUI application. | Approved |
| ADR-007 | Python dependencies must be isolated from system Python. | Approved |
| ADR-008 | Initial platform target is Kali Linux x86_64. | Approved |
| ADR-009 | Python 3.11+ application. | Approved |
| ADR-010 | PySide6 / Qt 6 desktop GUI. | Approved |
| ADR-011 | Python standard-library sqlite3; no ORM in v1. | Approved |
| ADR-012 | Versioned application-managed SQL schema migrations. | Approved |
| ADR-013 | Standard-library validation; typed application models where useful. | Approved |
| ADR-014 | QThread for UI workers and subprocess/PTY for native execution. | Approved |
| ADR-015 | XDG user data/state/cache directories. | Approved |
| ADR-016 | User-local installer using isolated venv. | Approved |
| ADR-017 | Source-build managed runtimes in v1; prebuilt runtime downloads are deferred. | Approved |
| ADR-018 | Stop application-managed sessions before GUI close in v1. | Approved |
| ADR-019 | User-local installation only in v1. | Approved |
| ADR-020 | Xfce is the initial desktop environment test target. | Approved

## 2. Proposed technical baseline

The v1 implementation baseline has been selected by the project decision maker and promoted to Approved records above. These are the remaining optional proposals.

| ID | Proposal | Reason | Status |
|---|---|---|---|
| PROP-009 | Consider an ORM only if query complexity justifies it. | Keep v1 dependency set small. | Proposed |
| PROP-010 | Evaluate .deb and AppImage after the user-local installer is validated. | Packaging compatibility must be demonstrated on target systems. | Proposed |

These remaining proposals are not required for v1. A later packaging or persistence enhancement must be recorded with rationale and compatibility implications.

## 3. Technical constraints

- Runtime installations must be isolated from one another.
- CPU and Vulkan variants from the same source commit must be able to coexist.
- Build profiles must be reproducible and recorded.
- A runtime is not Ready until executable discovery, dependency checks, and smoke tests pass.
- External runtimes are unmanaged; the application must not update or remove their files.
- Parameter support is determined per executable and version.
- Server startup arguments and request-time generation settings are different configuration domains.
- Interactive CLI requires terminal semantics; use a PTY.
- A process PID is not a stable process identity.
- Model registrations are references; do not copy or move model files.
- Execution and benchmark history must retain immutable snapshots.

## 4. Open questions to resolve before affected implementation

| ID | Question | Default recommendation | Needed by |
|---|---|---|---|
| OPEN-005 | Which desktop environments should be tested beyond Xfce? | Add GNOME/KDE test coverage after v1 baseline. | Post-v1 |

## 5. Change control

A decision change must include:
1. The decision ID.
2. Old and new values.
3. Why the change is needed.
4. Affected documents, data, and runtime compatibility.
5. Migration or backward-compatibility plan.
6. Owner approval status.

Never silently change approved scope or promote a proposal to Approved.
