from pathlib import Path

from local_launcher.runtime import RuntimeBuilder


def test_find_executable_in_build_bin(tmp_path: Path) -> None:
    binary = tmp_path / "bin" / "llama-server"
    binary.parent.mkdir()
    binary.write_text("#!/bin/sh\nexit 0\n")
    binary.chmod(0o755)
    assert RuntimeBuilder._find(binary.parent, "llama-server") == str(binary.resolve())


def test_find_missing_executable(tmp_path: Path) -> None:
    assert RuntimeBuilder._find(tmp_path, "llama-cli") == ""


def test_remove_managed_runtime_only_inside_managed_root(tmp_path: Path) -> None:
    from local_launcher.paths import AppPaths

    paths = AppPaths(
        config=tmp_path / "config", data=tmp_path / "data",
        state=tmp_path / "state", cache=tmp_path / "cache",
        database=tmp_path / "data/app.sqlite3", runtimes=tmp_path / "data/runtimes",
        downloads=tmp_path / "cache/downloads", logs=tmp_path / "state/logs",
        backups=tmp_path / "data/backups",
    )
    paths.ensure()
    runtime_root = paths.runtimes / "cpu-test"
    runtime_root.mkdir(parents=True)
    (runtime_root / "manifest.json").write_text("{}")
    RuntimeBuilder(paths).remove({"managed": True, "root_path": str(runtime_root)})
    assert not runtime_root.exists()


def test_remove_rejects_external_runtime_and_outside_path(tmp_path: Path) -> None:
    from local_launcher.paths import AppPaths

    paths = AppPaths(
        config=tmp_path / "config", data=tmp_path / "data",
        state=tmp_path / "state", cache=tmp_path / "cache",
        database=tmp_path / "data/app.sqlite3", runtimes=tmp_path / "data/runtimes",
        downloads=tmp_path / "cache/downloads", logs=tmp_path / "state/logs",
        backups=tmp_path / "data/backups",
    )
    paths.ensure()
    outside = tmp_path / "external"
    outside.mkdir()
    (outside / "sentinel").write_text("keep")
    for runtime in (
        {"managed": False, "root_path": str(outside)},
        {"managed": True, "root_path": str(outside)},
    ):
        try:
            RuntimeBuilder(paths).remove(runtime)
        except ValueError:
            pass
        else:
            raise AssertionError("Unsafe runtime removal must be rejected")
    assert (outside / "sentinel").is_file()


def test_remove_rejects_empty_or_symlink_runtime_root(tmp_path: Path) -> None:
    from local_launcher.paths import AppPaths

    paths = AppPaths(
        config=tmp_path / "config", data=tmp_path / "data",
        state=tmp_path / "state", cache=tmp_path / "cache",
        database=tmp_path / "data/app.sqlite3", runtimes=tmp_path / "data/runtimes",
        downloads=tmp_path / "cache/downloads", logs=tmp_path / "state/logs",
        backups=tmp_path / "data/backups",
    )
    paths.ensure()
    external = tmp_path / "external"
    external.mkdir()
    symlink = paths.runtimes / "linked"
    symlink.symlink_to(external, target_is_directory=True)
    for root in ("", str(symlink)):
        try:
            RuntimeBuilder(paths).remove({"managed": True, "root_path": root})
        except ValueError:
            pass
        else:
            raise AssertionError("Empty or symlink runtime roots must be rejected")
    assert external.is_dir()
