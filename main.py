import sys

from PySide6.QtWidgets import QApplication

from ui.theme import apply_theme
from ui.window import MainWindow


def main():
    app = QApplication(sys.argv)
    app.setApplicationName("SystemPulse")
    app.setOrganizationName("SystemPulse")
    apply_theme(app)
    window = MainWindow()
    window.show()
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
