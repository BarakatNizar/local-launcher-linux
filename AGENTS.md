# Instructions for implementation agents

These instructions apply to any human or AI coding agent working in this repository.

## Before changing code

1. Read `README.md`.
2. Read `docs/SPECIFICATION.md` and `docs/DECISIONS.md`.
3. Read the module-specific specification before implementing that module.
4. Read `docs/IMPLEMENTATION_ROADMAP.md` and work only on the active approved milestone.
5. Check the current repository state and existing tests before making changes.

## Decision discipline

- Owner-approved decisions in `docs/DECISIONS.md` are binding.
- Proposed choices are recommendations, not owner-approved requirements. Do not silently freeze them.
- Open questions must be resolved with the project owner before they materially affect implementation.
- Do not add out-of-scope features to v1.
- Do not change a frozen decision merely because a different implementation is easier.

## Architecture rules

- Keep domain logic independent of PySide6, SQLite connection details, subprocesses, and direct filesystem mutation.
- GUI widgets must not issue raw SQL or launch native processes directly. Route persistence through the database API and execution through the process manager; consolidate further service boundaries when extending the code.
- Infrastructure implements interfaces/ports defined by the domain or application layer.
- Keep runtime discovery, parameter metadata, command construction, process supervision, and UI presentation separate.
- Use typed models and explicit validation at boundaries.
- Use database migrations for every schema change.
- Persist immutable configuration snapshots for executions and benchmark runs.

## Safety and operating-system rules

- Never run sudo or request elevated privileges automatically.
- Never use system Python pip, `pip install --user`, or `--break-system-packages`.
- Do not alter GPU drivers, kernel settings, boot configuration, or system services automatically.
- Do not execute user-controlled input through a shell.
- Default all server bindings to loopback.
- Redact credentials from logs and diagnostic exports.
- Never delete or move user model files during registration or workspace deletion.
- Never kill a process based only on a stored PID; verify process identity.

## Engineering quality

- Add unit tests for domain and application logic.
- Add integration tests for database, runtime discovery, command generation, and process supervision.
- Add hardware-dependent tests as opt-in system tests; do not make ordinary CI require a Vulkan GPU.
- Handle failures explicitly and preserve diagnostic context.
- Avoid broad exception swallowing, implicit global state, and GUI-thread blocking.
- Keep dependencies bounded in pyproject.toml and review native/system dependency requirements.
- Update the relevant specification when implementation reveals a genuine mismatch.

## Delivery expectations

A milestone is complete only when its acceptance criteria pass, tests are added, documentation is updated, and the milestone's definition of done is recorded. Do not claim a feature is complete because its UI exists; the underlying behavior and failure paths must work.
