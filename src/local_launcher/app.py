from __future__ import annotations

import logging
import sys

from . import __version__
from PySide6.QtWidgets import QApplication, QMessageBox

from .database import Database
from .paths import AppPaths
from .ui import MainWindow


def main() -> int:
    paths = AppPaths.discover()
    paths.ensure()
    logging.basicConfig(
        filename=paths.logs / "application.log",
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s %(message)s",
    )
    app = QApplication(sys.argv)
    app.setApplicationName("Local Launcher Linux")
    app.setApplicationVersion(__version__)
    app.setOrganizationName("LocalLauncherLinux")
    try:
        database = Database(paths.database)
        window = MainWindow(paths, database)
        window.show()
        return app.exec()
    except Exception as exc:
        logging.exception("Application startup failed")
        QMessageBox.critical(None, "Local Launcher Linux", f"Application failed to start:\n{exc}")
        return 1
