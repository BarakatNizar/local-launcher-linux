from __future__ import annotations

import os
from pathlib import Path


def test_main_window_constructs_offscreen(monkeypatch, tmp_path: Path) -> None:
    monkeypatch.setenv("QT_QPA_PLATFORM", "offscreen")
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path / "config"))
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path / "data"))
    monkeypatch.setenv("XDG_STATE_HOME", str(tmp_path / "state"))
    monkeypatch.setenv("XDG_CACHE_HOME", str(tmp_path / "cache"))

    from PySide6.QtWidgets import QApplication

    from local_launcher.database import Database
    from local_launcher.paths import AppPaths
    from local_launcher.ui import MainWindow

    app = QApplication.instance() or QApplication([])
    app.setQuitOnLastWindowClosed(False)
    paths = AppPaths.discover()
    paths.ensure()
    database = Database(paths.database)

    window = MainWindow(paths, database)
    assert window.windowTitle() == "Local Launcher Linux"
    assert window.stack.count() == 7
    assert window.cli_interactive.isChecked() is True
    assert window.cli_interactive.isEnabled() is False
    assert window.cli_prompt.isEnabled() is False
    assert len(database.workspaces()) == 1

    window.close()
    app.processEvents()


def test_cli_one_shot_and_interactive_command_modes(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setenv("QT_QPA_PLATFORM", "offscreen")
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path / "config"))
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path / "data"))
    monkeypatch.setenv("XDG_STATE_HOME", str(tmp_path / "state"))
    monkeypatch.setenv("XDG_CACHE_HOME", str(tmp_path / "cache"))

    from PySide6.QtWidgets import QApplication

    from local_launcher.database import Database
    from local_launcher.paths import AppPaths
    from local_launcher.ui import MainWindow

    app = QApplication.instance() or QApplication([])
    app.setQuitOnLastWindowClosed(False)
    paths = AppPaths.discover()
    paths.ensure()
    database = Database(paths.database)
    workspace_id = database.workspaces()[0]["id"]

    model_path = tmp_path / "fixture.gguf"
    model_path.write_bytes(b"fixture-model")
    model_id = database.create_model("CLI fixture", model_path, {}, workspace_id)

    executable = tmp_path / "llama-cli"
    executable.write_text(
        "#!/bin/sh\n"
        'if [ "$1" = "--help" ]; then\n'
        "  printf '%s\\n' \\\n"
        "    ' -m, --model FNAME model path' \\\n"
        "    ' -p, --prompt PROMPT prompt text' \\\n"
        "    ' -i, --interactive interactive mode' \\\n"
        "    ' -c, --ctx-size N context length' \\\n"
        "    ' --temp FLOAT temperature' \\\n"
        "    ' --top-p FLOAT top p' \\\n"
        "    ' --top-k N top k'\n"
        "  exit 0\n"
        "fi\n"
        "exit 0\n",
        encoding="utf-8",
    )
    executable.chmod(0o755)
    runtime_id = database.register_runtime({
        "name": "CLI fixture runtime",
        "backend": "cpu",
        "managed": False,
        "root_path": str(tmp_path),
        "cli_path": str(executable),
        "version": "fixture",
        "status": "READY",
        "manifest": {},
    })

    window = MainWindow(paths, database)
    window.config_workspace.setCurrentIndex(window.config_workspace.findData(workspace_id))
    window.config_model.setCurrentIndex(window.config_model.findData(model_id))
    window.config_runtime.setCurrentIndex(window.config_runtime.findData(runtime_id))
    window.config_mode.setCurrentText("cli")

    window.cli_interactive.setChecked(False)
    window.cli_prompt.setText("Explain local inference with spaces")
    command, config, _ = window._build_command("cli")
    assert config["interactive"] is False
    assert "-p" in command
    assert command[command.index("-p") + 1] == "Explain local inference with spaces"
    assert "-i" not in command

    window.cli_interactive.setChecked(True)
    command, config, _ = window._build_command("cli")
    assert config["interactive"] is True
    assert "-i" in command
    assert "-p" not in command

    window.close()
    app.processEvents()
