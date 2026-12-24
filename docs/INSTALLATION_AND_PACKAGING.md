# Installation and packaging

## 1. Platform target

Initial target: Kali Linux x86_64 with Xfce as the first desktop environment. The installer detects Linux, architecture, distribution identity and kernel separately. Other Linux distributions may work but are not yet a release-validated target.

## 2. Python isolation

The installer creates a dedicated user-local virtual environment under:

- Application environment: $XDG_DATA_HOME/local-launcher-linux/venv (default ~/.local/share/local-launcher-linux/venv)
- Launcher: ~/.local/bin/local-launcher
- Desktop entry: $XDG_DATA_HOME/applications/local-launcher-linux.desktop

Python dependencies never install into system Python. The installer does not use sudo, pip --user, or --break-system-packages.

The Python package currently requires Python 3.11+ and pins the GUI dependency to PySide6 >=6.12.1 and <6.13. Native Qt and graphics/window-system shared libraries remain host OS dependencies and are diagnosed separately.

## 3. Manual APT prerequisites

The installer only diagnoses prerequisites. The user installs OS packages explicitly.

Core:
- python3
- python3-venv
- python3-pip
- git
- cmake
- ninja-build
- build-essential
- libegl1
- libgl1
- libopengl0
- libxcb-cursor0
- libxkbcommon-x11-0

Vulkan runtime builds additionally require:
- libvulkan-dev
- vulkan-tools (diagnostic utility)
- a compatible vendor GPU driver and Vulkan ICD

The CPU runtime does not require Vulkan.

## 4. Installer workflow

1. Detect Linux and require x86_64.
2. Report distribution and kernel independently.
3. Check Python 3.11+ and venv support.
4. Report existing llama-server, llama-cli and llama-bench.
5. Report Git, CMake, Ninja and C++ compiler.
6. Report Qt native libraries.
7. Report Vulkan headers, loader and vulkaninfo.
8. Create or update the isolated venv.
9. Install/upgrade the project into that venv.
10. Validate PySide6 import and offscreen Qt startup.
11. Install the user launcher and desktop entry.

The installer never installs OS packages or changes graphics drivers.

## 5. Runtime build dependencies

See RUNTIME_MANAGER.md. Runtime builds are started from the GUI but run as the normal user. CPU and Vulkan builds are isolated and may coexist. The source commit and build options are recorded in a manifest.

## 6. Upgrade and uninstall

Re-run scripts/install.sh from the updated repository to upgrade the application package in the same venv. User database and runtime folders are outside the venv and remain in place.

scripts/uninstall.sh removes the application venv, launcher and desktop entry. It preserves the database, backups, logs, cache and managed runtime directories. Model files and external runtimes are never removed.

## 7. Packaging posture

The supported install form for this beta is the repository's user-local installer. Debian package and AppImage builds are deferred until clean Kali/Xfce install, upgrade, Qt plugin, Vulkan loader and uninstall tests have passed.

## 8. Target-machine validation

Automated CI cannot prove:
- Xfce desktop entry behavior;
- real GUI display and scaling;
- successful llama.cpp build with the target C++ toolchain;
- real CPU inference;
- Vulkan device enumeration and layer offload;
- clean uninstall preserving the owner’s files.

Those checks must be recorded before a 1.0 release.
