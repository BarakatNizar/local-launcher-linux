# Data model and persistence

## 1. Database baseline

SQLite is the application's only structured database. The current schema version is **6**. Each migration is recorded in schema_migrations and upgrades an existing database without deleting its records.

Connections enable foreign keys and an 8-second busy timeout. WAL mode is enabled. JSON documents are stored as validated JSON text. Persistent model and runtime paths are absolute and normalized. UUID strings identify records and timestamps are UTC ISO-8601.

Full process output is stored in per-session log files; SQLite stores paths, state, telemetry and structured events.

## 2. Implemented tables

### workspaces

Fields: id, name, description, created_at, updated_at, archived_at.

Rules:
- At least one active workspace remains.
- A workspace with active sessions cannot be archived.
- Archive preserves its model links, profiles and historical records.
- Permanent deletion is allowed only after archive and only when no session or benchmark history references the workspace.

### models

Fields: id, label, primary_path, file_size, mtime_ns, architecture, quantization, context_length, metadata_json, created_at.

A model is a global catalog record, not a workspace-specific copy. primary_path points to the first GGUF shard when a model uses the standard contiguous shard naming convention.

### model_assets

Fields: id, model_id, asset_type, file_path, file_size, mtime_ns, created_at, label, metadata_json.

Supported asset types: primary, shard, mmproj, lora, vocabulary, auxiliary.

Rules:
- A model owns one primary asset and may own additional assets.
- file_path is globally unique in the asset registry.
- Standard GGUF shard sets are discovered by their filename pattern and must be complete before registration.
- Removing an asset removes only its registry row. It never deletes the original file.
- The primary asset cannot be unlinked independently of the model.

### workspace_models

Fields: id, workspace_id, model_id, created_at, label_override, notes, tags_json.

Unique constraint: (workspace_id, model_id).

The global model label is the default display label. label_override, notes and tags_json are workspace-specific. A model may be linked to several workspaces with different labels and notes.

### runtimes

Fields: id, name, backend, managed, root_path, server_path, cli_path, bench_path, version, source_commit, status, manifest_json, created_at.

CPU and Vulkan variants are separate runtime records. Managed runtimes are built under the application runtime directory. External runtimes are unmanaged and are never modified or deleted by the application. Removal marks a runtime record REMOVED; a managed runtime directory is deleted only after checking that its path is contained beneath the managed runtime root and no session uses it.

### config_profiles and config_revisions

config_profiles fields: id, workspace_id, model_id, runtime_id, name, mode, config_json, revision, created_at, updated_at.

config_revisions fields: id, profile_id, revision, config_json, created_at.

A profile revision is immutable. Saving an existing profile creates the next revision. The stored JSON retains typed controls, runtime-specific dynamic parameters, and raw arguments. Execution records also store their own configuration snapshot.

### sessions

Fields: id, workspace_id, model_id, runtime_id, mode, status, pid, host, port, command_json, config_json, started_at, ended_at, exit_code, log_path.

A stored PID is informational and is never sufficient authorization to signal a process. Only process handles owned by the current supervisor are stopped. Interactive CLI sessions use a PTY.

### telemetry_samples

Fields: id, session_id, captured_at, measurements_json.

Stores manually requested or automatically sampled server health, metrics, slots and process information. Automatic sampling rotates through active server sessions and is configurable from the Sessions page.

### events

Fields: id, timestamp, level, category, message, details_json, session_id.

### benchmark_runs

Fields: id, workspace_id, model_id, runtime_id, kind, status, started_at, ended_at, config_json, result_json, output_path.

Native llama-bench output is retained as raw output. Server benchmark records contain request samples and measured summaries. A server run associated with an external server can be saved against the model selected in the current workspace; the runtime reference remains null.

### settings

Fields: key, value_json, updated_at.

Secrets are not stored in settings. Secret-valued command-line parameters remain blocked until an OS credential-store integration exists.

## 3. Relationships and deletion rules

- A workspace links to global models through workspace_models.
- A model owns one or more model_assets.
- A workspace-model link owns workspace-specific labels, notes and tags.
- Profiles reference a workspace, model and optional runtime.
- Profile revisions belong to profiles.
- Sessions reference a workspace and model; runtime references become null if the runtime record is later removed.
- Sessions own telemetry samples and may be referenced by events.
- Benchmark runs reference their workspace and model and optionally a runtime.

Deletion rules:
- Workspace archive is the default reversible action.
- Permanent workspace deletion is blocked when session or benchmark history exists.
- Unlinking a model from a workspace does not delete the global model record or asset files.
- Removing an asset does not delete its source file.
- Runtime removal is blocked while sessions use it.
- Model source files are never moved, copied, renamed or deleted.

## 4. Important indexes

- workspace_models(workspace_id, model_id) UNIQUE
- model_assets(model_id)
- model_assets(file_path) UNIQUE
- sessions(started_at DESC)
- sessions(status)
- events(timestamp DESC)
- benchmark_runs(started_at DESC)
- telemetry_samples(session_id, captured_at DESC)

## 5. Backup and restore

Backup uses SQLite's online backup API and does not include GGUF models or runtime binaries.

Restore workflow:
1. Copy the selected backup to a temporary file.
2. Run SQLite quick_check and verify the Local Launcher schema marker/version.
3. Reject backups created by a newer application version.
4. Save the current database as a pre-restore recovery copy.
5. Checkpoint the current WAL and atomically replace the active database.
6. Apply any required forward migrations.
7. Roll back to the recovery copy if migration fails.

The UI exposes both Backup database and Restore database actions.

## 6. Migration policy

Every schema change increments SCHEMA_VERSION and records its migration in schema_migrations. Migrations preserve existing records and include tests for the prior schema. Application startup never resets or recreates a populated database.
