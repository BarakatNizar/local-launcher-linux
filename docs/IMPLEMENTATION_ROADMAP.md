# Implementation roadmap

## 1. Delivery principles

- Implement the product in dependency order.
- Keep the application runnable at every milestone.
- Do not begin a later subsystem while its required interfaces are unresolved.
- Complete tests and acceptance criteria alongside each milestone.
- Keep owner-approved decisions fixed; resolve Proposed/Open items before they affect implementation.

## 2. Milestones

### M0 — Specification approval

Deliver:
- approved technology baseline;
- reviewed architecture/data model;
- confirmed runtime installation policy;
- parameter-registry contract;
- UI navigation and behavior;
- test and release strategy.

Exit criteria: all implementation-blocking Open decisions in DECISIONS.md are resolved or explicitly deferred with a safe default.

### M1 — Application foundation

Implement:
- Python package and isolated venv setup;
- application entry point;
- PySide6 shell if approved;
- configuration/data/state/cache path manager;
- SQLite connection and migration runner;
- structured logging;
- service composition and dependency diagnostics.

Exit criteria: clean installation launches a shell, initializes a database, and does not modify system Python.

### M2 — Runtime Manager

Implement:
- runtime manifest/schema;
- source ref/commit resolver;
- source acquisition;
- prerequisite probes;
- CPU build;
- Vulkan build;
- staging and atomic promotion;
- executable discovery;
- capability snapshot;
- smoke tests;
- update/rollback/remove;
- external runtime discovery.

Exit criteria: CPU runtime works; Vulkan runtime works on an eligible test device; variants coexist; failure does not corrupt a Ready runtime.

### M3 — Model Library and Workspaces

Implement:
- workspace CRUD/archive;
- model and asset registration;
- GGUF metadata inspection;
- shard/companion validation;
- path availability checks;
- global model library;
- workspace-model associations.

Exit criteria: multiple workspaces can share external model files with no copies or destructive file operations.

### M4 — Configuration Engine

Implement:
- executable help capture;
- versioned parser/adapters;
- parameter metadata catalog;
- server API schema integration;
- categorized Advanced UI;
- profile revisions;
- validation;
- raw arguments;
- argv and request preview;
- profile import/export.

Exit criteria: selected runtime's supported settings are exposed or explicitly classified unclassified; no stored setting is silently discarded; argv tests pass.

### M5 — Execution Manager

Implement:
- server process service;
- readiness and port checks;
- interactive CLI PTY;
- one-shot CLI;
- process-group supervision;
- stdout/stderr capture;
- stop/restart;
- process identity and recovery;
- session persistence.

Exit criteria: launch and stop both modes reliably, including the required failure cases.

### M6 — Monitoring and logging

Implement:
- health checks;
- slots/metrics adapters;
- process CPU/RAM telemetry;
- Vulkan telemetry where available;
- UI monitoring;
- event search;
- log rotation;
- diagnostics report.

Exit criteria: no false zero values; active sessions and historical events are traceable.

### M7 — Benchmark Lab

Implement:
- llama-bench runner and parser;
- native benchmark suite definitions;
- server benchmark runner;
- streaming timing and concurrency;
- result statistics;
- comparison rules;
- CSV/JSON export.

Exit criteria: both benchmark types are reproducible and retain raw output and environment snapshots.

### M8 — Hardening and distribution

Implement:
- backup/restore;
- secret handling;
- recovery;
- uninstall behavior;
- packaging;
- desktop launcher;
- accessibility and DPI checks;
- clean-install/update testing;
- release documentation.

Exit criteria: all mandatory release gates pass on target Kali environment.

## 3. Dependency graph

`M0 -> M1 -> M2 -> M3 -> M4 -> M5 -> M6 -> M7 -> M8`

Some M3 and M2 work may proceed in parallel after database and application interfaces are agreed, but do not build Configuration Studio against an unvalidated or undefined runtime capability interface.

## 4. Definition of done per milestone

- Scope implemented exactly as specified.
- Unit and integration tests added.
- System tests added where applicable.
- Database migrations reviewed.
- Failure paths tested.
- Logs and diagnostics added.
- UI remains responsive.
- Documentation updated.
- Acceptance matrix evidence recorded.
- No unresolved critical defects.

## 5. Suggested issue breakdown

Use GitHub Issues or project tracking with labels:
- milestone:M1 ... milestone:M8
- area:architecture
- area:installer
- area:runtime
- area:models
- area:configuration
- area:execution
- area:monitoring
- area:benchmarking
- area:security
- type:feature, bug, test, documentation, research
- priority:P0 ... P3

Each implementation issue should include:
- specification references;
- scope and explicit non-goals;
- dependencies;
- expected behavior;
- acceptance tests;
- failure behavior;
- documentation impact.

## 6. Agent workflow

For each milestone:
1. Read the relevant specification sections.
2. Inspect the actual repository state.
3. Propose a small implementation plan before editing.
4. Implement one coherent issue at a time.
5. Add tests with each change.
6. Run formatting, linting, typing, unit/integration tests.
7. Report changed files, commands run, results, and remaining risks.
8. Update roadmap status only after evidence supports completion.

Do not claim a milestone complete from generated code without executing its tests.
