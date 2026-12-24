# Execution Manager

## 1. Responsibilities

The Execution Manager launches and supervises llama.cpp server and CLI sessions, records lifecycle events, captures output, and recovers management state after application restarts.

Server and interactive CLI behavior differ and must use separate orchestration services over shared low-level process infrastructure.

## 2. Server sessions

A server session includes:
- workspace and model association;
- runtime and actual server executable;
- configuration profile revision and immutable snapshot;
- bind host and port;
- process and process-group identity;
- stdout/stderr log references;
- readiness state;
- health/metrics capabilities;
- start, ready, stop, and exit timestamps;
- exit code and failure details.

Default binding is 127.0.0.1. Binding to 0.0.0.0 or a non-loopback interface requires a warning and explicit confirmation.

### Server lifecycle

`CREATED -> VALIDATING -> STARTING -> LOADING_MODEL -> RUNNING -> STOPPING -> STOPPED`

Failure/exception states:
- VALIDATION_FAILED
- PORT_CONFLICT
- START_FAILED
- MODEL_LOAD_FAILED
- STARTUP_TIMEOUT
- CRASHED
- TERMINATED_EXTERNALLY
- RECOVERY_REQUIRED

A process is RUNNING only after the selected runtime's health/readiness contract reports ready. Process existence alone is insufficient.

### Health monitoring

Use endpoint capabilities discovered for the pinned server version. The current server documentation includes a health endpoint; commonly it reports a not-ready status while loading and success when ready. Treat exact response semantics as adapter-versioned behavior.

If metrics and slots endpoints are available/enabled, collect them at a configurable interval. Do not assume endpoint availability across all versions or launch settings.

### Port handling

- Check for an existing listener before launch.
- Treat the pre-check as advisory; the OS bind result is authoritative.
- Report the actual bind error and owning process information where safe.
- Never silently choose a different port unless the user enables an explicit auto-select policy.
- Persist the chosen host/port.

## 3. CLI sessions

Support:
- interactive PTY sessions;
- one-shot prompt execution;
- prompt file input where supported;
- system/instruction prompt where supported;
- cancellation and controlled termination;
- output capture and timing extraction.

Interactive mode must use a PTY (pseudo-terminal) and support:
- terminal input;
- output streaming;
- resize events;
- interrupt signal behavior;
- terminal encoding;
- bounded scrollback;
- safe handling of control sequences.

Do not render raw terminal escape sequences as trusted rich text. Sanitize or render them through a controlled terminal-output component.

## 4. Process supervisor

Use process APIs with explicit argv arrays, explicit cwd, and a controlled environment. Do not use shell=True.

The supervisor must:
- drain stdout and stderr continuously to prevent pipe backpressure;
- write output to per-session log files;
- publish bounded UI updates;
- record process exit code;
- create a process group/session where appropriate;
- send graceful termination first;
- wait a configured grace period;
- force termination only after timeout;
- record every stop attempt and outcome.

Interactive CLI uses a PTY rather than ordinary separate pipes.

## 5. Process identity and recovery

A PID can be recycled. Store a process identity tuple sufficient to validate the original process, such as:
- PID;
- process start time from /proc where available;
- executable path;
- command-line fingerprint;
- process group/session identifier;
- application session UUID in controlled environment when possible.

On application startup:
1. Load sessions previously considered active.
2. Inspect the OS process.
3. Verify identity, not just PID existence.
4. Reattach monitoring when safe and supported.
5. Otherwise mark the session RECOVERY_REQUIRED or TERMINATED_EXTERNALLY.
6. Never send a signal to an unverified process.

The initial v1 can recover status and logs without promising full PTY reattachment if the GUI was terminated. This limitation must be explicit in the UI.

## 6. GUI shutdown behavior

Before closing, show the user's configured behavior:
- Stop managed sessions.
- Leave server sessions running and record them for later discovery.
- Cancel close and return to the application.

Interactive PTY CLI sessions should normally be stopped when the owning GUI closes unless a supported reattachment mechanism is implemented and validated.

The final default must be confirmed in the open decisions.

## 7. Concurrency and responsiveness

- Process launch, health checks, log parsing, and telemetry must not block the GUI event loop.
- Limit concurrent builds and benchmarks according to user/system resources.
- Provide cancellation where the underlying operation can stop safely.
- Use bounded queues for UI log updates.
- Avoid accumulating unlimited stdout in memory.

## 8. Failure handling

Every failure must have:
- stable failure code;
- user-facing explanation;
- diagnostic detail;
- related session/runtime/model IDs;
- log file references;
- remediation when known.

Never swallow exceptions and leave the session indefinitely in STARTING or STOPPING.

## 9. Required tests

Test invalid model paths, missing executable, port collision, slow model loading, readiness timeout, server crash, externally killed process, PID reuse, stop timeout, output flood, CLI PTY input, PTY resize, Unicode, interrupt behavior, and GUI shutdown with active sessions.
