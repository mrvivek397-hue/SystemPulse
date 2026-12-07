import sys
from pathlib import Path

from PySide6.QtCore import QStandardPaths
from PySide6.QtWidgets import QApplication, QDialog, QMessageBox

from core.auth import LocalCredentials
from core.version import VERSION
from ui.packaging_check import run_check
from ui.profile import open_preferences
from ui.sign_in import AUTH_ERRORS, SignInDialog
from ui.theme import apply_theme
from ui.window import MainWindow


def main():
    app = QApplication(sys.argv)
    app.setApplicationName("SystemPulse")
    app.setOrganizationName("SystemPulse")
    app.setApplicationVersion(VERSION)
    if len(sys.argv) == 3 and sys.argv[1] == "--packaging-check":
        return run_check(app, Path(sys.argv[2]))
    if sys.platform == "win32":
        from ctypes import windll

        windll.shell32.SetCurrentProcessExplicitAppUserModelID("SystemPulse.SystemPulse")
    profile_dir = QStandardPaths.writableLocation(QStandardPaths.StandardLocation.AppLocalDataLocation)
    try:
        if not profile_dir:
            raise OSError("No local application data directory")
        profile = Path(profile_dir)
        settings = open_preferences(profile)
        apply_theme(app, settings.value("appearance/light", False, type=bool),
                    min(18, max(13, settings.value("appearance/fontSize", 14, type=int))))
        sign_in = SignInDialog(LocalCredentials(profile / "credentials.sqlite3"))
    except AUTH_ERRORS:
        QMessageBox.critical(None, "SystemPulse", "SystemPulse couldn’t open its local application data.")
        return 1
    if sign_in.exec() != QDialog.DialogCode.Accepted:
        return 0
    window = MainWindow(settings)
    available = window.screen().availableGeometry()
    window.resize(min(window.width(), available.width() - 36),
                  min(window.height(), available.height() - 64))
    window.show()
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
