# Data model and persistence

## 1. Database requirements

SQLite is the sole application database in v1.

Use foreign-key enforcement, transactional writes, WAL mode where supported, a busy timeout, versioned migrations, and explicit backup/restore. Store JSON documents as validated JSON text; do not assume SQLite has a native JSON column type.

Use UUID text identifiers and UTC ISO-8601 timestamps. Persistent model and runtime paths must be absolute and normalized.

The database is for structured application state. Full stdout/stderr remains in rotating files, with database references and structured events.

## 2. Core entities

### workspaces

- id (UUID, primary key)
- name (required)
- description
- created_at, updated_at
- archived_at (nullable)
- sort_order

Rules: names are unique among active workspaces if the owner chooses this UX; archiving does not delete linked history. Deletion must be explicit and must never delete global model assets or runtime installations.

### models

- id
- label
- architecture
- parameter_count (nullable)
- quantization (nullable)
- context_length_metadata (nullable)
- format (GGUF in v1)
- metadata_json
- notes
- created_at, updated_at
- availability_state

A model record represents a logical model, not a workspace-specific copy.

### model_assets

- id
- model_id (FK)
- asset_role (primary_gguf, shard, mmproj, lora, vocabulary, auxiliary, other)
- absolute_path
- file_size_bytes
- mtime_ns_at_scan
- quick_fingerprint
- sha256 (nullable; full hashing may run in background)
- metadata_json
- last_verified_at
- availability_state

Rules: a model may have multiple assets. Validate complete shard sets where detectable. Never move/copy assets. A path may be reused by a model asset only under an explicit duplicate-registration policy.

### workspace_models

- id
- workspace_id (FK)
- model_id (FK)
- workspace_label (nullable)
- notes (nullable)
- tags_json
- preferences_json
- created_at

Unique constraint: (workspace_id, model_id).

### configuration_profiles

- id
- workspace_model_id (FK)
- name
- execution_mode (server or cli)
- description
- created_at, updated_at
- archived_at (nullable)

### configuration_revisions

- id
- profile_id (FK)
- revision_number
- runtime_compatibility_json
- process_options_json
- generation_defaults_json
- mode_options_json
- raw_arguments_json
- created_at
- created_by (local user label, optional)

Unique constraint: (profile_id, revision_number). Revisions are immutable. Editing a profile creates a new revision. Each execution references a revision when available and also saves its own immutable execution snapshot.

### runtime_installations

- id
- display_name
- source_repository
- source_ref
- source_commit
- source_archive_sha256 (nullable)
- upstream_version
- backend (cpu or vulkan)
- build_configuration_json
- compiler_fingerprint_json
- installation_path
- manifest_path
- managed (boolean)
- status (staging, building, validating, ready, failed, outdated, removing)
- created_at, installed_at, last_validated_at
- failure_summary (nullable)

An installation is one build variant. CPU and Vulkan variants may share a source commit but have independent IDs and paths.

### runtime_executables

- id
- runtime_id (FK)
- logical_role (server, cli, bench)
- actual_executable_path
- actual_name
- version_output
- file_fingerprint
- validation_state
- capabilities_revision_id (nullable)

Do not assume executable names remain unchanged across upstream releases.

### runtime_capabilities

- id
- runtime_id (FK)
- executable_id (FK)
- capability_schema_version
- discovered_at
- help_text_path
- parsed_options_json
- server_api_schema_json (nullable)
- discovery_warnings_json

Keep immutable capability snapshots so old profiles and execution records can be interpreted against the capabilities that existed at the time.

### execution_sessions

- id
- workspace_id (FK)
- workspace_model_id (FK)
- runtime_id (FK)
- executable_id (FK)
- profile_revision_id (nullable FK)
- mode (server or cli)
- status
- pid (nullable)
- process_start_identity (nullable)
- process_group_id (nullable)
- server_host (nullable)
- server_port (nullable)
- config_snapshot_json
- environment_snapshot_json
- started_at, ready_at, ended_at
- exit_code (nullable)
- stdout_log_path, stderr_log_path
- failure_code, failure_summary

### telemetry_samples

- id
- session_id (FK)
- captured_at
- measurements_json

Stores on-demand health, metrics, slots, and process snapshots for each session.

### execution_events

- id
- session_id (FK)
- timestamp
- severity
- event_code
- message
- details_json

### telemetry_samples

- id
- session_id (FK)
- timestamp
- source
- measurements_json

Telemetry sampling and retention must be configurable.

### benchmark_suites

- id
- workspace_id (FK)
- name
- benchmark_type (native or server)
- definition_json
- created_at, updated_at

### benchmark_suite_cases

- id
- suite_id (FK)
- case_order
- name
- parameters_json

### benchmark_runs

- id
- suite_id (nullable FK)
- workspace_id (FK)
- workspace_model_id (FK)
- runtime_id (FK)
- status
- runtime_snapshot_json
- model_snapshot_json
- configuration_snapshot_json
- system_snapshot_json
- started_at, ended_at
- raw_output_path
- failure_summary

### benchmark_results

- id
- run_id (FK)
- case_id (nullable FK)
- metric_code
- metric_value (nullable)
- unit
- aggregation (raw, mean, median, p95, p99, stdev, min, max)
- sample_count
- details_json

### application_settings

- key (primary key)
- value_json
- updated_at

Do not store plaintext API secrets here. Store a credential reference to the OS credential store where supported.

### application_events

- id
- timestamp
- category
- severity
- event_code
- workspace_id (nullable FK)
- session_id (nullable FK)
- message
- details_json

## 3. Relationships

- A workspace links to models through workspace_models.
- A model owns one or more model_assets.
- A workspace_model owns profiles.
- A profile owns immutable revisions.
- A runtime owns executable records and capability snapshots.
- A session references a runtime, executable, workspace model, and optional profile revision.
- A session owns events and telemetry.
- A benchmark run references the exact runtime, model, and configuration snapshots used.

## 4. Required indexes

At minimum:
- workspaces(archived_at, name)
- models(label)
- model_assets(absolute_path)
- workspace_models(workspace_id, model_id) UNIQUE
- configuration_profiles(workspace_model_id, execution_mode)
- configuration_revisions(profile_id, revision_number) UNIQUE
- runtime_installations(status, backend, source_commit)
- runtime_executables(runtime_id, logical_role)
- execution_sessions(status, started_at)
- execution_sessions(workspace_id, started_at)
- execution_events(session_id, timestamp)
- telemetry_samples(session_id, timestamp)
- benchmark_runs(workspace_id, started_at)
- benchmark_results(run_id, metric_code)

## 5. Integrity and deletion rules

- Use RESTRICT or explicit application-level deletion checks for shared assets and runtimes.
- Workspace deletion cannot cascade into global models or runtimes.
- Model deletion is blocked while referenced by workspace links, sessions, or benchmark history unless an explicit archival/purge policy is implemented.
- Runtime deletion is blocked while active sessions use it.
- Historical sessions and benchmark records retain their snapshots even if a profile or model catalog entry is archived.
- Profile revisions and execution snapshots are immutable.

## 6. Backup and restore

- Use SQLite's online backup API or another SQLite-supported consistent backup mechanism.
- Include settings, database, and application-owned manifests/log references in backup metadata.
- Do not include multi-gigabyte model files or runtime binaries by default.
- Validate restore into a separate path before replacing the active database.
- Record backup creation time, schema version, and application version.

## 7. Migration policy

Every schema change requires a migration with:
- upgrade behavior;
- downgrade behavior where safe;
- backup requirement if destructive;
- data-preservation tests;
- migration from the previous released schema.

Never delete and recreate the user's database as an application startup shortcut.
