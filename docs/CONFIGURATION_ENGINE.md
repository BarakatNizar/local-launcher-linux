# Configuration Engine

## 1. Goal

Provide an Advanced-first configuration editor that exposes the options supported by the selected llama.cpp executable and preserves settings across runtime upgrades.

A hard-coded, permanently static parameter list is not acceptable.

## 2. Configuration domains

Keep three distinct domains:

### A. Process-startup options

Arguments supplied when starting the server or CLI process. Examples include model path, context, batch sizes, threads, GPU layers, cache types, host, port, and server behavior.

### B. Request-time generation options

Settings applied to individual inference requests or server defaults where the pinned server API supports them. Examples may include temperature, top-k, top-p, min-p, penalties, seed, stop sequences, grammar, and output limits.

Do not assume every API field is a command-line flag, or that every CLI option is available as a request parameter.

### C. Mode-specific options

Server-only and CLI-only behavior. Examples include bind address, port, slots/metrics exposure, interactive prompt behavior, prompt files, conversation/system prompt, and terminal-specific options.

The final categories and controls must be derived from the runtime adapter's capability data and API schema for the pinned runtime.

## 3. Capability discovery

For each runtime executable:
1. Capture executable version/build identity.
2. Capture help output.
3. Parse recognized option names, aliases, arity, and visible defaults where possible.
4. Match options against a versioned application metadata catalog.
5. Query or load the server API schema corresponding to the pinned runtime where available.
6. Store a capability snapshot.
7. Mark unclassified options for raw/advanced handling.
8. Record discovery warnings and parser confidence.

Help parsing alone cannot reliably determine all option types, constraints, dependencies, or API request behavior. Use metadata catalog entries and API specifications as enrichment, not as proof of runtime support.

## 4. Parameter metadata schema

Each catalog entry should support:
- stable application parameter ID;
- CLI flag and aliases, if applicable;
- API field/path, if applicable;
- display label;
- category and subcategory;
- description/help text;
- source URL and source version/commit;
- value type: boolean, integer, float, string, path, enum, list, key-value, structured object;
- arity and repeatability;
- valid values/ranges/patterns when known;
- runtime/executable applicability;
- mode applicability;
- actual upstream default, if discoverable;
- application recommendation, kept separate from upstream default;
- restart-required flag;
- dependencies/conflicts;
- serialization rule;
- validation function identifier;
- discovery status and confidence.

Never invent a default, valid range, or accepted enum value. Unknown metadata must remain unknown and be displayed as such.

## 5. Capability states

A parameter may be:
- Supported: discovered and mapped.
- Supported-unclassified: exposed by the executable but lacks rich metadata.
- API-only: accepted by a request or server API schema, not a process flag.
- Unsupported: saved by the user but absent from the selected runtime.
- Deprecated: still accepted by the runtime but marked obsolete upstream.
- Unknown: support could not be verified.

Unsupported values must be preserved in stored profiles and shown with a warning. They must not be silently deleted or passed automatically to a different runtime.

## 6. Advanced UI requirements

- Advanced mode is the default.
- Category navigation and global search.
- Search by display name, flag, API field, category, or description.
- Group related parameters and show context-sensitive help.
- Show actual upstream default separately from application recommendations.
- Show unit and valid range only when verified.
- Mark server-only, CLI-only, restart-required, deprecated, and unsupported values.
- Support per-field reset, profile reset, and diff between revisions.
- Allow favorite/pinned parameters.
- Provide a raw arguments editor with validation and warnings.
- Provide a read-only command/JSON request preview.
- Show why an option is hidden or unavailable.

A Basic view may be added later, but it must be a filtered presentation of the same configuration model, not a second source of configuration truth.

## 7. Validation

Validation has layers:
1. Type validation.
2. Value/range/enum validation using verified metadata.
3. Path and asset validation.
4. Cross-option dependency/conflict validation.
5. Runtime/executable compatibility validation.
6. Model architecture/backend compatibility checks where known.
7. Final validation immediately before launch.

Validation returns structured issues with severity, parameter ID, message, and remediation.

Do not block all launches for non-fatal warnings, but never ignore fatal incompatibilities.

## 8. Profile and snapshot semantics

A profile is a named mutable pointer to immutable revisions.
- Saving changes creates a new profile revision.
- Executions reference a selected revision.
- Every execution copies an immutable effective configuration snapshot.
- The snapshot includes defaults applied by the application and the exact arguments/request defaults planned.
- Editing a profile later cannot mutate prior sessions or benchmarks.

## 9. Argument construction

Generate a structured argument vector, never a shell string.

Example internal representation:

`[
  "/managed/runtime/bin/llama-server",
  "--model",
  "/models/example.gguf",
  "--ctx-size",
  "8192",
  "--host",
  "127.0.0.1"
]`

The command preview is for display only. Execution passes the argument vector directly to the process API with a controlled environment and working directory.

Rules:
- Never interpolate user text into a shell command.
- Preserve list/repeated-option semantics.
- Resolve paths to validated absolute paths.
- Detect duplicate or conflicting flags.
- Do not pass API-only options to the process.
- Do not pass server flags to the CLI or vice versa.
- Raw arguments are tokenized/validated as argument data, not evaluated by a shell.
- Mark unrecognized raw arguments and require explicit user acknowledgment.

## 10. Runtime upgrades

When a profile is opened with a different runtime:
- compare stored settings against the new capability snapshot;
- identify removed, renamed, changed, and newly available options;
- keep the original revision immutable;
- offer a migrated copy for review;
- never rewrite historical snapshots;
- require successful validation before launch.

## 11. Required tests

- Parse fixture help output from several pinned versions.
- Preserve unknown arguments.
- Map aliases without duplicate emission.
- Test server/CLI separation.
- Test request-time versus process-time settings.
- Test repeatable/list arguments.
- Test paths with spaces and Unicode.
- Test deprecated/unsupported settings.
- Verify that generated argv exactly matches expected tokens.
- Verify no shell is invoked.
