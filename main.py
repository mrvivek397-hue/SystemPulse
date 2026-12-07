import sys
from pathlib import Path

from PySide6.QtGui import QFont
from PySide6.QtWidgets import QApplication

from ui.window import MainWindow


def main():
    app = QApplication(sys.argv)
    app.setApplicationName("SystemPulse")
    app.setFont(QFont("Segoe UI", 10))
    stylesheet = Path(__file__).resolve().parent / "assets" / "graphite.qss"
    app.setStyleSheet(stylesheet.read_text(encoding="utf-8"))
    window = MainWindow()
    window.show()
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
