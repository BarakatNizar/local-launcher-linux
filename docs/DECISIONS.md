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

## 2. Proposed technical baseline

These recommendations were proposed during planning. They are useful defaults but are not separately owner-confirmed decisions.

| ID | Proposal | Reason | Status |
|---|---|---|---|
| PROP-001 | Python 3 application. | Native Linux integration and user requirement for isolated Python dependencies. | Proposed |
| PROP-002 | PySide6 / Qt 6 GUI. | Mature native desktop widgets, threading, and Linux integration. | Proposed |
| PROP-003 | SQLAlchemy 2 for persistence. | Explicit data models and transaction management. | Proposed |
| PROP-004 | Alembic for SQLite schema migrations. | Versioned, reversible schema evolution where supported. | Proposed |
| PROP-005 | Pydantic for boundary/configuration validation. | Typed validation and structured errors. | Proposed |
| PROP-006 | Qt worker threads for GUI tasks; subprocess/PTY for native processes. | Keep the GUI responsive while preserving Linux process control. | Proposed |
| PROP-007 | User-space application data under XDG directories. | Avoid unnecessary system-wide state. | Proposed |
| PROP-008 | First distribution target is a user-local installer; evaluate .deb and AppImage after packaging proof. | Keep the first install path simple and reversible. | Proposed |

Before Stage 1 implementation, confirm or replace these proposed choices. A change should be recorded here with date, rationale, consequences, and migration implications.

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
| OPEN-001 | Confirm Python + PySide6 as the implementation stack? | Approve proposed baseline. | Stage 1 |
| OPEN-002 | Confirm SQLAlchemy + Alembic + Pydantic? | Approve proposed baseline. | Stage 1 |
| OPEN-003 | Should managed source builds be the only supported install method, or should signed prebuilt releases also be supported? | Support source builds first; add prebuilt artifacts only after provenance/compatibility rules are defined. | Stage 2 |
| OPEN-004 | Should a server be allowed to remain running after the GUI closes? | Offer explicit Stop all / Leave managed sessions running choice. | Stage 5 |
| OPEN-005 | Which desktop environments must be tested beyond the current Kali environment? | Xfce first; additional environments best-effort until selected. | Packaging |
| OPEN-006 | Should the application support system-wide installation? | User-local install first. | Packaging |

## 5. Change control

A decision change must include:
1. The decision ID.
2. Old and new values.
3. Why the change is needed.
4. Affected documents, data, and runtime compatibility.
5. Migration or backward-compatibility plan.
6. Owner approval status.

Never silently change approved scope or promote a proposal to Approved.
