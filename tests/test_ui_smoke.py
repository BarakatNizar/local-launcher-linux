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
