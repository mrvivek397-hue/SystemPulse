"""Local assets and cached, high-DPI surfaces for the glass theme."""
from functools import lru_cache
import math
from pathlib import Path

from PySide6.QtCore import QByteArray, QRectF, Qt
from PySide6.QtGui import (
    QColor, QFont, QFontDatabase, QIcon, QImage, QLinearGradient, QPainter,
    QPainterPath, QPen, QPixmap, QRadialGradient,
)
from PySide6.QtSvg import QSvgRenderer
from PySide6.QtWidgets import QWidget

ASSETS = Path(__file__).resolve().parents[1] / "assets"
IVORY = "#F5F1E8"
SECONDARY = "#B4BECE"
CORAL = "#FF786E"
PEACH = "#F2A68F"
CPU = "#79C9E8"
MEMORY = "#C5A1E8"
STORAGE = "#A3BE8C"
NAVY = "#111C30"


def rgba(color, opacity):
    result = QColor(color)
    result.setAlphaF(opacity)
    return result


@lru_cache(maxsize=48)
def icon(name, color=SECONDARY):
    source = (ASSETS / "lucide" / f"{name}.svg").read_bytes()
    svg = source.replace(b"currentColor", color.encode()).replace(b'stroke-width="2"', b'stroke-width="1.65"')
    renderer = QSvgRenderer(QByteArray(svg))
    result = QIcon()
    for ratio in (1, 1.25, 1.5, 2, 3):
        pixels = round(24 * ratio)
        pixmap = QPixmap(pixels, pixels)
        pixmap.fill(Qt.GlobalColor.transparent)
        painter = QPainter(pixmap)
        renderer.render(painter)
        painter.end()
        pixmap.setDevicePixelRatio(ratio)
        result.addPixmap(pixmap)
    return result


def apply_theme(app):
    font_id = QFontDatabase.addApplicationFont(str(ASSETS / "fonts" / "Manrope-Regular.ttf"))
    QFontDatabase.addApplicationFont(str(ASSETS / "fonts" / "Manrope-SemiBold.ttf"))
    families = QFontDatabase.applicationFontFamilies(font_id)
    font = QFont(families[0] if families else "Segoe UI")
    font.setPixelSize(14)
    tabular = QFont.Tag.fromString("tnum")
    if tabular is not None:
        font.setFeature(tabular, 1)
    app.setFont(font)
    app.setWindowIcon(QIcon(str(ASSETS / "systempulse.ico")))
    app.setStyleSheet((ASSETS / "reeded.qss").read_text(encoding="utf-8"))


class GlassBackground(QWidget):
    def __init__(self):
        super().__init__()
        self.glass = True
        self._cache_key = None
        self._image = QImage()

    def set_glass(self, enabled):
        self.glass = enabled
        self._image = QImage()
        self._cache_key = None
        self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        if not self.glass:
            painter.fillRect(self.rect(), QColor(NAVY))
            return
        ratio = self.devicePixelRatioF()
        key = (self.width(), self.height(), ratio)
        if key != self._cache_key:
            self._image = self._render(ratio)
            self._cache_key = key
        painter.drawImage(0, 0, self._image)

    def _render(self, ratio):
        width, height = self.width(), self.height()
        image = QImage(math.ceil(width * ratio), math.ceil(height * ratio),
                       QImage.Format.Format_ARGB32_Premultiplied)
        image.setDevicePixelRatio(ratio)
        image.fill(QColor(NAVY))
        painter = QPainter(image)
        base = QLinearGradient(0, 0, width, height)
        base.setColorAt(0, QColor("#111C30"))
        base.setColorAt(1, QColor("#17263D"))
        painter.fillRect(self.rect(), base)

        glow = QRadialGradient(width * .74, height * .17, max(width * .64, height * .65))
        for position, color, opacity in (
            (0, CORAL, .49), (.24, PEACH, .26), (.57, CORAL, .09), (1, CORAL, 0),
        ):
            glow.setColorAt(position, rgba(color, opacity))
        painter.fillRect(self.rect(), glow)

        # Render one repeating flute across the backing image, once per size or DPI.
        for x in range(0, width, 13):
            rib = QLinearGradient(x, 0, x + 13, 0)
            for offset, color, opacity in (
                (0, "#050A13", .13), (.22, "#050A13", .03),
                (.63, IVORY, .045), (.84, IVORY, .018), (1, "#050A13", .13),
            ):
                rib.setColorAt(offset, rgba(color, opacity))
            painter.fillRect(x, 0, 13, height, rib)
        painter.end()
        return image


class GlassPanel(QWidget):
    def __init__(self, parent=None, *, rail=False):
        super().__init__(parent)
        self.glass = True
        self.rail = rail

    def set_glass(self, enabled):
        self.glass = enabled
        self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        box = QRectF(self.rect()).adjusted(.5, .5, -.5, -.5)
        radius = 19
        path = QPainterPath()
        path.addRoundedRect(box, radius, radius)
        if self.glass:
            surface = QLinearGradient(0, 0, 0, box.height())
            surface.setColorAt(0, rgba("#35445C" if not self.rail else "#25334A", .83))
            surface.setColorAt(1, rgba("#17263D", .86 if self.rail else .78))
            painter.fillPath(path, surface)
            highlight = QLinearGradient(0, 0, 0, max(38, box.height()))
            highlight.setColorAt(0, rgba(IVORY, .27))
            highlight.setColorAt(.75, rgba(IVORY, .09))
            highlight.setColorAt(1, rgba(IVORY, .12))
            painter.strokePath(path, QPen(highlight, 1))
        else:
            painter.fillPath(path, QColor("#202E44" if not self.rail else "#19263B"))
            painter.strokePath(path, QPen(QColor("#3D4B61"), 1))
