# Runtime Manager

## 1. Purpose and scope

The Runtime Manager owns llama.cpp runtime acquisition, build, validation, registration, selection, update, rollback, and removal.

Owner-approved v1 backends:
- CPU: required baseline.
- Vulkan: supported GPU backend.

Other backends are out of v1 scope.

Managed runtimes are installed under the application's user-owned data directory. External installations may be discovered and registered as unmanaged. The application must never update or remove files belonging to an unmanaged runtime.

## 2. Runtime identity

A runtime installation is a specific combination of:
- upstream repository;
- resolved immutable source commit;
- upstream version/tag when available;
- backend;
- CMake options;
- compiler and toolchain fingerprint;
- build type and relevant environment;
- produced executable set.

Two variants built from the same source commit are separate runtime installations. CPU and Vulkan variants must coexist.

Never identify a runtime only by a mutable branch name or by the executable's filename.

## 3. Source acquisition

Support a pinned release/tag or explicit commit. A Latest channel may resolve the upstream default branch, but it must resolve to and record an immutable commit before building.

Acquisition steps:
1. Validate repository URL against the configured upstream allowlist.
2. Resolve ref to commit SHA.
3. Clone/fetch into a staging directory.
4. Verify checked-out HEAD equals the resolved commit.
5. Record commit and available source integrity metadata.
6. Preserve source acquisition logs.

Do not execute an unreviewed remote installer script through a shell.

## 4. Build profiles

The managed build explicitly enables the common library, tools, and server (`LLAMA_BUILD_COMMON=ON`, `LLAMA_BUILD_TOOLS=ON`, `LLAMA_BUILD_SERVER=ON`). It disables upstream tests, examples and the optional unified app (`LLAMA_BUILD_TESTS=OFF`, `LLAMA_BUILD_EXAMPLES=OFF`, `LLAMA_BUILD_APP=OFF`). In current upstream CMake, the standalone CLI and benchmark targets are built under the tools tree. A runtime is not Ready unless all three logical v1 executables—server, CLI, and benchmark—are present and their paths are recorded.

### CPU

- Use upstream's documented default CPU build configuration.
- Detect compiler and CPU instruction-set capability.
- Do not compile instructions unsupported by the target CPU.
- Record compiler, CMake, Ninja/Make, build type, and effective CMake cache.
- Provide a conservative portable build option if native tuning is unsafe.

### Vulkan

- Configure the upstream Vulkan backend using the option supported by the pinned source revision (currently documented as GGML_VULKAN). Require CMake 3.22.1 or newer for the current upstream Shaderc build path, and check the selected revision's documented requirements before starting the build.
- Check build-time Vulkan development headers and loader.
- Require Python 3 and CMake 3.22.1 or newer for the current upstream Shaderc build path.
- Detect the runtime Vulkan loader, ICD, and physical device separately.
- Record device name, vendor/device identifiers, driver, API version, and capabilities where obtainable.
- Validate that llama.cpp actually enumerates and uses the device; merely finding a Vulkan shared library is insufficient.

The build system must inspect upstream documentation and CMake options for the selected commit rather than assuming option names and dependencies never change.

## 5. Prerequisite classes

Keep these classes separate:

### Application prerequisites
Python runtime, virtual-environment support, GUI libraries, SQLite support, and application libraries.

### Build prerequisites
Git, CMake at the required version, C/C++ compiler and linker, build tool, development headers, and backend-specific build dependencies.

### Runtime prerequisites
Shared libraries, Vulkan loader, Vulkan ICD/driver, device nodes/permissions where applicable, and compatible system runtime.

A missing Vulkan build prerequisite must not block CPU installation. A missing Vulkan device must not block the GUI or CPU runtime.

## 6. Installation state machine

`DISCOVERED -> RESOLVING_SOURCE -> DOWNLOADING -> CHECKING_DEPENDENCIES -> CONFIGURING -> BUILDING -> STAGING -> VALIDATING -> READY`

Failure states include:
- SOURCE_RESOLUTION_FAILED
- DOWNLOAD_FAILED
- DEPENDENCY_MISSING
- CONFIGURATION_FAILED
- BUILD_FAILED
- STAGING_FAILED
- VALIDATION_FAILED
- CANCELLED

State transitions and their timestamps must be recorded. A failed or cancelled install is never selectable as a ready runtime.

## 7. Build isolation and atomic install

- Build under an application-owned staging path.
- Never compile as root.
- Never overwrite a Ready runtime in place.
- Use a unique build directory per runtime identity.
- Install binaries and required runtime assets into a new versioned path.
- Validate the staged installation.
- Atomically rename/promote the staged directory to its final path.
- Retain failed build logs and allow explicit cleanup.
- Keep old runtimes until the user explicitly removes them.

Do not permanently retain large build directories unless the user enables a rebuild cache. Source and build cache cleanup must not remove installed executable files.

## 8. Executable discovery

The runtime adapter must resolve logical roles:
- server;
- cli;
- bench.

Expected names include llama-server, llama-cli, and llama-bench, but upstream may add aliases or a unified llama command. Resolve actual command names and invocation forms from the pinned source/build. Do not assume a binary exists merely because its role is selected in the UI.

For each executable:
1. Resolve absolute path.
2. Check file type and executable permissions.
3. Capture version/build output.
4. Capture help output.
5. Check shared-library dependencies.
6. Discover capabilities.
7. Run a safe version/help smoke test.
8. Record validation outcome.

## 9. Runtime manifest

Write a manifest inside every managed runtime. It should include:
- manifest schema version;
- runtime UUID;
- source URL, ref, commit, and upstream version;
- backend and build profile;
- CMake cache/effective options;
- toolchain fingerprints;
- executable paths, roles, hashes, and version output;
- shared-library/build dependency summary;
- validation checks and timestamps;
- install and build logs.

The database runtime row points to the manifest. On startup, compare the database record to the manifest and filesystem; never assume they always agree.

## 10. Update, rollback, and removal

- Updating creates a new runtime installation.
- Do not mutate the source commit of an existing runtime.
- Let the user choose the default runtime.
- Keep the previous working runtime after successful update until explicitly removed.
- Rollback is selecting a previous Ready runtime.
- Block removal while active sessions use the runtime.
- External runtimes may be unregistered, but their files are never deleted.

## 11. Smoke tests

CPU runtime:
- executable launches and reports version;
- model metadata/load smoke test succeeds;
- short inference completes when a test model is available.

Vulkan runtime:
- executable launches;
- Vulkan backend is reported;
- at least one eligible device is enumerated;
- a small model or controlled test load confirms offloading;
- CPU fallback remains available.

Do not treat compilation success alone as runtime validation.

## 12. References

- [llama.cpp build guide](https://github.com/ggml-org/llama.cpp/blob/master/docs/build.md)
- [llama.cpp repository and tools](https://github.com/ggml-org/llama.cpp)
- [Kali Python external package guidance](https://www.kali.org/docs/general-use/python3-external-packages/)

Upstream documentation is mutable. At implementation time, use the documentation and CMake options from the exact pinned commit.
