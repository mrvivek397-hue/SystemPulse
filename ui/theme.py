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
IVORY = "#F0EBE2"
BEIGE = "#DAD5C8"
SECONDARY = "#B6B4AF"
AMBER = "#FFAD59"
ORANGE = "#F5A15C"
TERRACOTTA = "#A65336"
COPPER = "#C47750"
CRITICAL = "#E87972"
NAVY = "#1C2733"
DEEP = "#17222E"
SLATE = "#263544"
ELEVATED = "#303F4E"
CREAM = "#F8E8D8"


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


@lru_cache(maxsize=1)
def load_fonts():
    families = []
    for family, bold in (("Inter", "Medium"), ("Manrope", "SemiBold")):
        font_id = QFontDatabase.addApplicationFont(str(ASSETS / "fonts" / f"{family}-Regular.ttf"))
        QFontDatabase.addApplicationFont(str(ASSETS / "fonts" / f"{family}-{bold}.ttf"))
        names = QFontDatabase.applicationFontFamilies(font_id)
        families.append(names[0] if names else "Segoe UI")
    return families


def apply_theme(app, light=False, font_size=14):
    body, heading = load_fonts()
    font = QFont(body)
    font.setPixelSize(font_size)
    tabular = QFont.Tag.fromString("tnum")
    if tabular is not None:
        font.setFeature(tabular, 1)
    app.setFont(font)
    app.setWindowIcon(QIcon(str(ASSETS / "systempulse.ico")))
    stylesheet = (ASSETS / "amber.qss").read_text(encoding="utf-8")
    tokens = {
        "@text": NAVY if light else IVORY, "@muted": "#554A41" if light else SECONDARY,
        "@surface": "#FAF2E8" if light else SLATE, "@tableAlt": "#F2E7DB" if light else ELEVATED,
        "@border": "#C8AC97" if light else "#52606A",
        "@selection": "#EBC6A7" if light else "#774F38", "@selectedText": DEEP if light else IVORY,
        "@heading": heading, "@feedback": TERRACOTTA if light else AMBER,
        "@baseSize": font_size, "@smallSize": font_size - 1, "@brandSize": font_size + 6,
        "@heroSize": 48 + (font_size - 14), "@compactSize": 42 + (font_size - 14),
        "@pageSize": 28 + (font_size - 14), "@sectionSize": font_size + 5,
        "@metricSize": 30 + (font_size - 14), "@summarySize": font_size + 8,
    }
    for token, value in tokens.items():
        stylesheet = stylesheet.replace(token, str(value))
    app.setStyleSheet(stylesheet)


class GlassBackground(QWidget):
    def __init__(self):
        super().__init__()
        self.glass = True
        self.light = False
        self._cache_key = None
        self._image = QImage()

    def set_appearance(self, glass, light):
        self.glass, self.light = glass, light
        self._image = QImage()
        self._cache_key = None
        self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        if not self.glass:
            painter.fillRect(self.rect(), QColor("#F6ECE1" if self.light else NAVY))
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
        image.fill(QColor("#F6ECE1" if self.light else NAVY))
        painter = QPainter(image)
        base = QLinearGradient(0, 0, width, height)
        base.setColorAt(0, QColor("#FFF5E9" if self.light else NAVY))
        base.setColorAt(1, QColor("#DEC9B7" if self.light else DEEP))
        painter.fillRect(self.rect(), base)
        blocks = (
            (.53, 0, .29, 1, SLATE, .55), (.80, 0, .20, 1, DEEP, .48),
            (.53, .87, .18, .13, AMBER, .16), (.71, .87, .29, .13, TERRACOTTA, .22),
        )
        for x, y, w, h, color, opacity in blocks:
            painter.fillRect(QRectF(width*x, height*y, width*w, height*h),
                             rgba(color, opacity * (.32 if self.light else 1)))
        for x, y, radius, color, strength in (
            (.24, 1.03, .44, AMBER, .94), (.76, 1.12, .49, TERRACOTTA, .9),
            (.59, 1.10, .26, ORANGE, .52),
        ):
            glow = QRadialGradient(width*x, height*y, max(width, height)*radius)
            for stop, opacity in ((0, 1), (.32, .75), (.65, .23), (1, 0)):
                glow.setColorAt(stop, rgba(color, strength * opacity * (.36 if self.light else 1)))
            painter.fillRect(self.rect(), glow)
        painter.end()
        return image


class GlassPanel(QWidget):
    def __init__(self, parent=None, *, rail=False, feature=False):
        super().__init__(parent)
        self.glass = True
        self.light = False
        self.rail = rail
        self.feature = feature

    def set_appearance(self, glass, light):
        self.glass, self.light = glass, light
        self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        if self.rail:
            if self.glass:
                rail = QLinearGradient(0, 0, self.width(), self.height())
                for position, color in ((0, "#F6E3D2"), (.55, "#E9D8C9"), (1, "#FFCEA2")):
                    rail.setColorAt(position, QColor(color))
                painter.fillRect(self.rect(), rail)
            else:
                painter.fillRect(self.rect(), QColor(CREAM))
            return
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        box = QRectF(self.rect()).adjusted(1, 1, -1, -2)
        path = QPainterPath()
        path.addRoundedRect(box, 19, 19)
        if not self.glass:
            surface = CREAM if self.feature else "#FFF5E9" if self.light else ELEVATED
            painter.fillPath(path, QColor(surface))
        else:
            painter.fillPath(path.translated(0, 1), rgba(DEEP, .13))
            surface = QLinearGradient(0, 0, self.width() * .25, box.height())
            colors = (("#FAF0E6", 1), ("#F1CDB2", 1)) if self.feature else (
                (("#FFFFFF", .91), ("#FFF5E9", .87)) if self.light else
                ((ELEVATED, .75), (SLATE, .74))
            )
            for position, (color, alpha) in zip((0, 1), colors):
                surface.setColorAt(position, rgba(color, alpha))
            painter.fillPath(path, surface)
            if self.feature or self.property("warmPanel"):
                glow = QRadialGradient(self.width()*.17, box.height()*1.12, max(box.height(), self.width()*.65))
                glow.setColorAt(0, rgba(ORANGE, .65 if self.feature else .37))
                glow.setColorAt(1, rgba(TERRACOTTA, 0))
                painter.fillPath(path, glow)
        painter.strokePath(path, QPen(rgba(COPPER if self.light or self.feature else IVORY, .28), 1))
