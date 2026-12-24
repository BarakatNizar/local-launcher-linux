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
