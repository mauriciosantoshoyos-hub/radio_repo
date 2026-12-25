"""Start the app: DPI policy, settings, logging, crash handler, window."""

from __future__ import annotations

import sys
import traceback
from types import TracebackType

from PySide6.QtCore import QSettings, Qt
from PySide6.QtGui import QGuiApplication
from PySide6.QtWidgets import QApplication, QMessageBox, QStyleFactory

from ws1040.shell import logs
from ws1040.ui.mainwindow import MainWindow


def main(argv: list[str]) -> int:
    """Run the window until it closes.

    Args:
        argv: Command line; a file path opens that file.

    Returns:
        The exit status.
    """
    # Fractional scaling (125%, 150%) stays sharp instead of rounding to whole steps.
    QGuiApplication.setHighDpiScaleFactorRoundingPolicy(Qt.HighDpiScaleFactorRoundingPolicy.PassThrough)
    app = QApplication(argv)
    app.setApplicationName("ws1040-programmer")
    app.setOrganizationName("ws1040-programmer")
    app.setDesktopFileName("ws1040-programmer")
    app.setStyle(QStyleFactory.create("Fusion"))
    folder = logs.log_folder()
    log = logs.setup(folder)
    cleaned = logs.cleanup(folder)
    if not isinstance(cleaned, int):
        log.error("Log cleanup failed", extra={"ev": "logs.cleanup_failed", "reason": cleaned.msg})
    log.info("Started", extra={"ev": "app.start"})

    def crash(kind: type[BaseException], value: BaseException, tb: TracebackType | None) -> None:
        log.error("Unexpected error", extra={"ev": "app.crash", "err": "".join(traceback.format_exception(kind, value, tb))[-900:]})
        QMessageBox.critical(None, "Unexpected error", f"Something went wrong: {value}\n\nYour edits are still open.")

    sys.excepthook = crash
    settings = QSettings(QSettings.Format.IniFormat, QSettings.Scope.UserScope, "ws1040-programmer", "ws1040-programmer")
    window = MainWindow(settings, log)
    window.show()
    if len(argv) > 1:
        window.open_path(argv[1])
    return app.exec()
