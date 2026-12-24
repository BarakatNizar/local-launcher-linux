# Installation and packaging

## 1. Goals

Install the desktop application without contaminating system Python. Keep application dependencies, llama.cpp runtimes, model files, user data, and logs in clearly separated locations.

Initial platform: Kali Linux x86_64. Detect the actual distribution and kernel independently.

## 2. Python isolation

- Use a dedicated virtual environment for application Python dependencies.
- Pin application dependencies in a lock file.
- Invoke the environment's Python executable explicitly.
- Never use system-wide pip, `pip install --user`, sudo pip, or `--break-system-packages`.
- Do not assume the system Python minor version; detect and validate it.
- Check venv/ensurepip availability and show an actionable prerequisite message.
- Keep native system libraries separate from Python packages.

Kali documents PEP 668/external management and recommends apt for packaged libraries or virtual environments/pipx for isolated applications. The project should use a dedicated application environment because it needs its own pinned GUI/runtime dependencies.

## 3. Proposed XDG locations

These are proposed defaults; confirm before implementation.

- Config: `~/.config/local-launcher-linux/`
- Data: `~/.local/share/local-launcher-linux/`
- State/logs: `~/.local/state/local-launcher-linux/`
- Cache: `~/.cache/local-launcher-linux/`
- Desktop entry: `~/.local/share/applications/`

User must be able to inspect and configure storage locations where safe. Do not place model files inside the application data directory by default.

## 4. Two-stage setup

The user-local installer performs a non-fatal prerequisite diagnostic before creating the venv. It reports existing llama-server/llama-cli/llama-bench, Git, CMake, Ninja, C++ compiler, Vulkan headers, Vulkan loader, and vulkaninfo. Missing llama.cpp tools do not block installation because the Runtime Manager can build a managed runtime later. Missing build/Vulkan dependencies are reported with manual APT guidance; the installer never installs system packages itself.

### Bootstrap installer

1. Detect OS distribution, version, kernel, and architecture.
2. Check supported Python version and venv support.
3. Check required native GUI/runtime libraries.
4. Create isolated application environment.
5. Install pinned Python dependencies.
6. Validate Qt startup and SQLite.
7. Register application launcher.
8. Start first-run setup.

### First-run setup

1. Inspect hardware, CPU features, RAM, disk, and GPU devices.
2. Check existing llama.cpp tools.
3. Register external installations as unmanaged if requested.
4. Check compiler/CMake/build tools.
5. Offer CPU runtime installation.
6. Offer Vulkan runtime only when build prerequisites are available.
7. Validate runtimes.
8. Initialize the database and default workspace.

## 5. Native GUI runtime dependencies

The Qt wheel provides Qt Python bindings and Qt libraries, but the host still needs compatible graphics/window-system libraries. On Kali/Debian, the baseline install guidance includes `libegl1`, `libgl1`, `libopengl0`, `libxcb-cursor0`, and `libxkbcommon-x11-0`. The bootstrap diagnostic should report missing libraries and provide package guidance; do not attempt privileged installation automatically.

## 6. Dependency categories

### Application dependencies
Python interpreter, venv support, GUI libraries, SQLite support, and application packages.

### Build dependencies
Git, CMake, C/C++ compiler and linker, build tool (Ninja or Make), and backend-specific development packages.

### Runtime dependencies
Shared libraries, Vulkan loader, Vulkan ICD/driver, and device permissions/capabilities.

A missing Vulkan dependency must not prevent CPU installation or application startup.

## 7. Privileged operations

- Application itself runs as the normal desktop user.
- Never launch the application as root as a requirement.
- APT package installation requires explicit confirmation and a reviewable package list.
- Prefer a separate installer step or carefully scoped privilege helper rather than asking the GUI to run arbitrary root commands.
- Never run a full system upgrade.
- Never replace GPU drivers or modify kernel settings automatically.
- Log package manager outcome and provide manual instructions if privilege elevation is unavailable.

## 8. Runtime build process

Use the Runtime Manager specification. Build llama.cpp as an unprivileged user in a staging directory. CPU and Vulkan variants are separate. Pin source commit and record CMake configuration/toolchain. A failed Vulkan build cannot modify a working CPU runtime.

## 9. Packaging strategy

Proposed sequence:
1. Developer install for local development.
2. User-local installer with isolated venv.
3. Evaluate Debian package (.deb) after dependency and desktop integration tests.
4. Evaluate AppImage only after Qt plugins, Vulkan loader interactions, and system library compatibility are proven.

Do not promise a universal AppImage until tested on target distributions. Do not bundle GPU drivers. Keep runtime installation/update lifecycle separate from application package upgrades.

## 10. Uninstall behavior

Offer clear options:
- remove application code and venv;
- retain or remove user configuration;
- retain or remove database/history;
- retain or remove managed llama.cpp runtimes;
- never remove external model files;
- never remove unmanaged runtime files.

Default should preserve user data and managed runtimes unless the user explicitly requests complete cleanup.

## 11. Diagnostics

Installation reports must include:
- distribution and kernel;
- architecture;
- Python/venv versions;
- Qt/application dependency status;
- compiler/CMake versions;
- Vulkan loader, ICD, device and driver status;
- writable storage and permissions;
- runtime build logs and smoke-test results.

## 12. References

- [Kali: Installing Python applications and external packages](https://www.kali.org/docs/general-use/python3-external-packages/)
- [llama.cpp build guide](https://github.com/ggml-org/llama.cpp/blob/master/docs/build.md)
- [XDG Base Directory Specification](https://specifications.freedesktop.org/basedir-spec/latest/)

References are implementation starting points; verify exact package names and upstream build requirements at the pinned versions.
