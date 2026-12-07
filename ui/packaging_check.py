"""Validate the frozen Qt runtime without accessing the user's profile."""
from pathlib import Path

from PySide6.QtCore import QSize
from PySide6.QtGui import QIcon
from PySide6.QtSvg import QSvgRenderer
from PySide6.QtWidgets import QApplication

from ui.dashboard import RESOURCE_SERIES
from ui.charts import PerformancePlot
from ui.theme import ASSETS, apply_theme, load_fonts


def run_check(app: QApplication, report: Path) -> int:
    try:
        apply_theme(app)
        if load_fonts() != ["Inter", "Manrope"]:
            raise RuntimeError("Bundled fonts could not be loaded")
        if not app.styleSheet().strip():
            raise RuntimeError("Bundled theme could not be loaded")
        if QIcon(str(ASSETS / "systempulse.ico")).pixmap(QSize(32, 32)).isNull():
            raise RuntimeError("Bundled application icon could not be loaded")
        for svg in (ASSETS / "lucide").glob("*.svg"):
            if not QSvgRenderer(str(svg)).isValid():
                raise RuntimeError(f"Could not load {svg.name}")
        required_icons = {"house", "cpu", "memory-stick", "hard-drive", "wifi", "list-tree",
                          "monitor", "settings", "panel-left", "panel-left-close", "sun", "moon",
                          "clock-3", "battery", "arrow-down", "arrow-up"}
        if not required_icons.issubset(svg.stem for svg in (ASSETS / "lucide").glob("*.svg")):
            raise RuntimeError("Bundled navigation or status icons are missing")
        if QIcon(str(ASSETS / "waveform.svg")).pixmap(QSize(32, 32)).isNull():
            raise RuntimeError("Bundled waveform could not be loaded")
        plot = PerformancePlot(RESOURCE_SERIES, percent=True)
        plot.close()
    except (OSError, RuntimeError) as error:
        report.write_text(f"FAILED: {error}\n", encoding="utf-8")
        return 1
    report.write_text("SystemPulse packaging check passed.\n", encoding="utf-8")
    return 0
