# Security and reliability

## 1. Threat model

The application runs locally but controls native executables, reads user-selected files, and can expose an HTTP server. Treat model paths, raw arguments, prompts, log contents, runtime source, and server bind settings as untrusted input.

## 2. Process execution

- Use argv arrays; never shell=True.
- Validate executable path and runtime manifest.
- Use a controlled environment and working directory.
- Avoid PATH ambiguity; prefer absolute executable paths.
- Drain stdout/stderr continuously.
- Apply resource/time limits where safe.
- Verify PID identity before signalling.
- Use process groups carefully; do not kill unrelated descendants.
- Record exact invocation and environment with secrets redacted.

## 3. Network exposure

- Default bind address is 127.0.0.1.
- Any non-loopback bind must show a clear warning and require confirmation.
- Display actual bind host and port, not only desired settings.
- Surface supported API authentication options for the pinned server version.
- Do not expose API keys in command previews, logs, error traces, or diagnostics.
- Do not assume localhost is safe from every local process; explain exposure to the user.

## 4. Credentials

- Store secrets in the desktop OS credential store where available.
- Store only credential identifiers/references in SQLite.
- If no secure store is available, either disable persistent secret storage or use an explicitly approved fallback with documented limitations.
- Never silently write secrets to plaintext application settings.

## 5. Filesystem safety

- Resolve and normalize paths.
- Handle symlinks deliberately.
- Validate readable model assets before launch.
- Do not move, rename, or delete model files.
- Use staging directories for runtime installation.
- Prevent path traversal in archive extraction.
- Reject unexpected symlink escapes from managed runtime directories.
- Make cleanup operations list exactly what will be deleted.

## 6. Runtime integrity

- Pin source commits.
- Record release/tag/commit and source integrity metadata.
- Do not execute arbitrary downloaded scripts.
- Build as the normal user.
- Validate staged binaries and dependencies.
- Keep managed and unmanaged runtime ownership separate.
- Never overwrite a Ready runtime in place.

## 7. Logs and diagnostics privacy

- Redact API keys, authorization headers, and secret-valued parameters.
- Do not export full prompts or model outputs unless the user explicitly chooses to include them.
- Make diagnostic export contents inspectable before saving.
- Apply log rotation and retention.
- Prevent unbounded telemetry and log growth.

## 8. Database reliability

- Enable foreign keys.
- Use transactions and migrations.
- Use a supported SQLite backup strategy.
- Validate restore before replacing current data.
- Handle database busy/locked errors with bounded retry and visible reporting.
- Never silently reset the database.

## 9. Failure and recovery

- Distinguish validation, process start, model load, runtime crash, external termination, and monitoring failure.
- Keep a structured event for every state transition.
- On restart, verify process identity before reconnecting.
- Never trust a PID alone.
- If safe recovery is not possible, mark the session unresolved and offer log/cleanup tools.

## 10. Privileged operations

No automatic root execution. Any OS package operation must show the exact packages and purpose and receive explicit user approval. No automatic system upgrade, driver replacement, kernel modification, or system service installation in v1.

## 11. Reliability targets

- GUI remains responsive during long operations.
- Failed runtime installs do not break existing runtimes.
- Failed model launches do not leave sessions indefinitely active.
- Database writes are transactional.
- History survives application upgrades.
- Shutdown and recovery behavior is explicit.
