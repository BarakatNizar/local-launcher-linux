# Architecture and module boundaries

## 1. Architectural style

Use a modular, layered desktop architecture with explicit boundaries:

- Presentation: PySide6 widgets/windows (proposed GUI framework).
- Application: use cases, orchestration, and DTOs.
- Domain: business rules and typed entities; no Qt, SQLAlchemy, subprocess, or OS imports.
- Infrastructure: SQLite repositories, filesystem, llama.cpp adapters, process supervision, hardware probes, and telemetry.
- Bootstrap: dependency checks, settings paths, migration runner, and application composition.

The proposed technology stack is recorded in [DECISIONS.md](DECISIONS.md). Do not treat proposed packages as frozen until confirmed.

## 2. High-level component map

`Presentation -> Application Services -> Domain / Ports <- Infrastructure Adapters`

### Presentation

- Main window and navigation.
- Dashboard.
- Workspace and model pages.
- Configuration Studio.
- Runtime Manager.
- Server and CLI session pages.
- Monitoring and Benchmark Lab.
- Logs, diagnostics, and settings.
- Dialogs and reusable form controls.

Presentation code must not issue SQL, construct process arguments, or directly mutate managed runtime directories.

### Application services

- WorkspaceService
- ModelLibraryService
- ModelMetadataService
- RuntimeRegistryService
- RuntimeInstallationService
- RuntimeCapabilityService
- ConfigurationProfileService
- ConfigurationValidationService
- CommandPlanningService
- ServerSessionService
- CliSessionService
- ProcessRecoveryService
- TelemetryService
- BenchmarkService
- BackupRestoreService
- DiagnosticsService

Services coordinate domain operations and infrastructure ports. They return typed result objects and structured errors.

### Domain

Core concepts:
- Workspace
- Model
- ModelAsset
- WorkspaceModel
- ConfigurationProfile
- ConfigurationRevision
- RuntimeInstallation
- RuntimeCapability
- ExecutionSession
- BenchmarkSuite
- BenchmarkRun
- BenchmarkResult

Domain services cover configuration compatibility, profile revision rules, session state transitions, benchmark comparability, and deletion policies.

### Infrastructure

- Database repositories and migration runner.
- Runtime source acquisition and build adapter.
- Executable discovery and capability inspection.
- Command argument builders.
- Process supervisor.
- PTY adapter.
- HTTP client for server health and metrics.
- Linux hardware/device probes.
- Structured and file logging.
- OS credential-store adapter (optional by platform capability).

## 3. Runtime adapter boundary

The application must not assume that every llama.cpp release ships identical binary names or option syntax.

Define a runtime adapter per detected build family/version. It should provide:
- executable-role resolution (server, CLI, benchmark);
- version/build identity;
- capability discovery;
- help output and structured metadata;
- command argument generation;
- server endpoint capabilities;
- validation and smoke-test recipes.

The product's logical roles remain server, CLI, and benchmark. The adapter maps these roles to the actual executable names and invocation forms present in a pinned upstream revision. This is important because upstream command packaging and aliases can evolve.

## 4. Process architecture

Each launched tool is an independent OS process. The supervisor owns:
- launch request validation;
- process start and identity metadata;
- stdout/stderr draining;
- PTY handling for interactive CLI;
- exit detection;
- graceful stop and forced-stop timeout;
- recovery and orphan detection.

Never block the Qt event loop waiting for a process or network response.

## 5. Data flow: server launch

1. UI submits workspace, model, runtime, profile revision, and server binding request.
2. Application service loads records and validates compatibility.
3. Runtime adapter resolves the server executable and capabilities.
4. Configuration service validates startup options and request defaults.
5. Command planner returns an argument vector plus redacted display preview.
6. Session service stores a CREATED session and immutable snapshots.
7. Process supervisor launches the process.
8. Health monitor polls the configured health endpoint until ready, failed, or timed out.
9. Telemetry and log services record observations.
10. Session service records terminal state and exit metadata.

## 6. Data flow: CLI launch

The CLI flow shares model/runtime/profile resolution but uses a PTY for interactive mode. It records terminal dimensions, exit code, start/end times, output log reference, and supported timing data. One-shot mode may use pipes if the selected executable does not require a TTY.

## 7. Data flow: runtime installation

1. Resolve selected release/tag/commit to an immutable commit.
2. Download/clone source into a staging directory.
3. Verify source identity/integrity.
4. Inspect prerequisites.
5. Create a build directory unique to runtime ID and backend.
6. Configure and compile without root privileges.
7. Stage binaries into a new runtime directory.
8. Validate linked libraries, version output, capability discovery, and smoke test.
9. Write manifest and atomically mark installation Ready.
10. Preserve prior runtime installations.

Failed installs remain diagnostic records and are not selectable.

## 8. Suggested package layout

This is a target structure, not code that already exists:

`
src/local_launcher/
  bootstrap/
  domain/
    workspaces/
    models/
    configuration/
    runtimes/
    execution/
    benchmarking/
  application/
    services/
    dto/
    ports/
  infrastructure/
    database/
    llama_cpp/
    processes/
    pty/
    http/
    hardware/
    telemetry/
    logging/
    filesystem/
  presentation/
    windows/
    pages/
    dialogs/
    components/
    viewmodels/
  resources/
tests/
  unit/
  integration/
  system/
`

Keep each module small and focused; avoid a single giant manager class.

## 9. Cross-cutting standards

- Use UTC timestamps internally and localize in the UI.
- Use UUIDs for persistent domain IDs.
- Use absolute normalized paths for executable/model assets.
- Validate all external inputs at service boundaries.
- Use transactions for multi-entity changes.
- Use structured log fields and stable event codes.
- Make long operations cancellable where safe.
- Make filesystem installs atomic using staging and rename.
- Ensure the GUI can display partial progress and actionable failure details.
