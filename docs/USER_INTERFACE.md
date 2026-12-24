# User interface specification

## 1. Product UX principles

- Native desktop experience.
- Advanced configuration is the default.
- High information density without sacrificing hierarchy.
- All long operations show progress, logs, and cancellation when safe.
- Never hide important incompatibility or runtime warnings.
- Use consistent status names and severity indicators.
- UI does not contain domain, database, or process-launch logic.

## 2. Main navigation

### Dashboard
- active server/CLI session summary;
- default runtime and backend availability;
- recent workspaces/models;
- recent failures and warnings;
- benchmark summary;
- quick actions to register model, create workspace, configure and launch.

### Workspaces
- list/create/rename/archive/restore/delete;
- workspace overview;
- associated models;
- profiles;
- sessions;
- benchmark suites and results;
- notes and workspace settings.

### Model Library
- register model/file set;
- list/search/filter;
- metadata inspection;
- assets and shard validation;
- missing/changed path warnings;
- link/unlink to workspace;
- rescan and optional full hash;
- never move/delete original assets.

### Runtime Manager
- installed managed runtimes;
- external unmanaged runtimes;
- source tag/commit;
- CPU/Vulkan backend;
- build/install/validation status;
- build logs;
- install, update, select default, rollback, remove;
- prerequisite/driver diagnostics.

### Configuration Studio
- profile selector and revision history;
- Advanced category tree and global search;
- per-parameter help/default/type/validity;
- supported/unsupported/deprecated state;
- raw arguments area;
- validation issues;
- command/request preview;
- save as new revision, duplicate, export/import, compare.

### Sessions
- filter by workspace/model/runtime/mode/status;
- start server;
- start interactive CLI;
- run one-shot CLI;
- inspect session details;
- stop/restart where valid;
- show health and log tail;
- show exact configuration snapshot.

### Monitor
- server health/readiness;
- active slots and metrics when supported;
- process CPU/RAM/threads;
- GPU metrics when available;
- generation and prompt throughput when reported;
- history graph and sampling interval.

### Benchmark Lab
- suites, cases, native/server type;
- run configuration;
- progress and logs;
- individual measurements;
- comparisons and export;
- comparability warnings.

### Logs & Diagnostics
- application and runtime logs;
- structured filters;
- search by event code/session/runtime/model;
- open full log files;
- export diagnostics with secret redaction.

### Settings
- paths and storage;
- default runtime;
- server close behavior;
- telemetry interval/retention;
- log retention;
- UI preferences;
- backup/restore;
- credentials integration status.

## 3. Shared interface behavior

- Persistent sidebar and page header.
- Workspace context visible when relevant.
- Non-blocking dialogs for long operations.
- Confirm destructive actions and externally exposed server bindings.
- Copyable paths, IDs, arguments, and diagnostic codes.
- Empty states explain the next valid action.
- Error states identify the failing subsystem and relevant log file.
- Support high-DPI scaling.
- Keyboard navigation and accessible labels.

## 4. Configuration Studio layout

Recommended three-panel layout:
1. Left: category tree.
2. Center: parameters and controls.
3. Right/context panel: help, validation, dependencies, and command preview.

Global search must filter the active runtime's capability set. Unknown parameters appear in an Unclassified/Raw area.

The UI must distinguish:
- actual upstream default;
- application recommendation;
- user's saved value;
- effective value after validation;
- unsupported or unavailable value.

## 5. Server session detail

Include:
- current lifecycle state;
- model, runtime, backend;
- bind address/port and local URL;
- health status and last check;
- PID/process identity summary;
- uptime;
- inference metrics;
- resource telemetry;
- stdout/stderr;
- stop action and safe termination feedback.

## 6. CLI session detail

Use a controlled terminal-like output component backed by PTY. Include input, output, terminal resize, interrupt, stop, scrollback, and session log access. Do not execute text pasted into the terminal through the application shell.

## 7. Visual design

A consistent dark/light theme may be offered. Use clear typographic hierarchy, restrained status colors, dense technical tables, and readable charts. The visual system is not a substitute for clear failure states or actionable diagnostics.

## 8. Loading and progress

Runtime builds and model operations must report phases and progress when the underlying tool provides it. When exact progress is unknowable, show an indeterminate operation with current phase and logs; do not fabricate percentages.

## 9. Responsive behavior

The minimum supported window size must be established during GUI implementation. Multi-panel screens should collapse sensibly at smaller window sizes; long configuration descriptions and log views must scroll rather than force content outside the window.
