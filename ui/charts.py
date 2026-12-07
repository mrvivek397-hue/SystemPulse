"""Timestamped histories, compact sparklines and full interactive plots."""
from bisect import bisect_left
from collections import deque
import math

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QBrush, QColor, QLinearGradient, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import QSizePolicy, QToolTip, QWidget
import pyqtgraph as pg

from ui.formatting import rate
from ui.theme import AMBER, CRITICAL, IVORY, NAVY, SECONDARY, rgba

HISTORY_SECONDS = 300


def series_color(color, light):
    if not light:
        return color
    return {IVORY: "#554139", AMBER: "#A65336", "#F5A15C": "#995827", "#D88964": "#873C29"}.get(color, color)


class History:
    def __init__(self):
        self.samples = deque()

    def append(self, timestamp, value):
        self.samples.append((timestamp, value))
        while self.samples[0][0] < timestamp - HISTORY_SECONDS:
            self.samples.popleft()

    def recent(self, now, seconds):
        return [(stamp - now, value) for stamp, value in self.samples if now - seconds <= stamp <= now]


class Sparkline(QWidget):
    def __init__(self, color, *, percent=True):
        super().__init__()
        self.color = color
        self.percent = percent
        self.setMinimumHeight(30)
        self.samples = []

    def set_samples(self, samples):
        self.samples = samples
        self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setPen(QPen(rgba(self.color, .18), 1))
        area = QRectF(self.rect()).adjusted(1, 2, -1, -2)
        painter.drawLine(area.bottomLeft(), area.bottomRight())
        painter.setPen(QPen(rgba(self.color, .97), 1.7))
        maximum = 100 if self.percent else max(1, max((value or 0 for _, value in self.samples), default=0))
        line = QPainterPath()
        fill_path = QPainterPath()
        previous = None
        for age, value in self.samples:
            if value is None:
                if previous is not None:
                    fill_path.lineTo(previous.x(), area.bottom())
                    fill_path.closeSubpath()
                previous = None
                continue
            point = QPointF(area.right() + area.width() * age / 60,
                            area.bottom() - area.height() * value / maximum)
            if previous is not None:
                line.lineTo(point)
                fill_path.lineTo(point)
            else:
                line.moveTo(point)
                fill_path.moveTo(point.x(), area.bottom())
                fill_path.lineTo(point)
                painter.drawPoint(point)
            previous = point
        if previous is not None:
            fill_path.lineTo(previous.x(), area.bottom())
            fill_path.closeSubpath()
        gradient = QLinearGradient(0, area.top(), 0, area.bottom())
        gradient.setColorAt(0, rgba(self.color, .37))
        gradient.setColorAt(1, rgba(self.color, .02))
        painter.fillPath(fill_path, gradient)
        painter.drawPath(line)


class UtilizationAxis(pg.AxisItem):
    def tickStrings(self, values, scale, spacing):
        return [f"{value:g}%" for value in values]


class ThroughputAxis(pg.AxisItem):
    units = "decimal"

    def tickStrings(self, values, scale, spacing):
        return [rate(value, self.units) for value in values]


class PerformancePlot(pg.PlotWidget):
    def __init__(self, series, *, percent):
        axis = UtilizationAxis("left") if percent else ThroughputAxis("left")
        super().__init__(background=None, axisItems={"left": axis})
        self.setBackground(QColor(0, 0, 0, 0))
        self.setStyleSheet("background: transparent; border: none;")
        self.viewport().setAutoFillBackground(False)
        self.viewport().setAttribute(Qt.WidgetAttribute.WA_OpaquePaintEvent, False)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Ignored)
        self.series = series
        self.units = "decimal"
        self.light = False
        self.percent = percent
        self.samples = {}
        self.seconds = 60
        self.setMinimumHeight(230)
        names = " and ".join(label for _, label, _ in series)
        self.setAccessibleName(f"{names} utilization chart" if percent else "Network throughput chart")
        plot = self.getPlotItem()
        plot.setMouseEnabled(x=False, y=False)
        plot.setMenuEnabled(False)
        plot.hideButtons()
        plot.getViewBox().setDefaultPadding(0)
        plot.showGrid(x=True, y=True, alpha=.09)
        self.curves = {
            key: plot.plot(pen=pg.mkPen(color, width=1.75), connect="finite",
                           antialias=True, fillLevel=0)
            for key, _, color in series
        }
        if percent:
            for value, shade in ((80, AMBER), (90, CRITICAL)):
                marker = pg.InfiniteLine(pos=value, angle=0, pen=pg.mkPen(rgba(shade, .5), width=1))
                plot.addItem(marker, ignoreBounds=True)

        self.cursor = pg.InfiniteLine(angle=90, pen=pg.mkPen(rgba(IVORY, .4)))
        plot.addItem(self.cursor, ignoreBounds=True)
        self.cursor.hide()
        self.scene().sigMouseMoved.connect(self.inspect)
        plot.setXRange(-60, 0, padding=0)
        plot.setYRange(0, 100 if percent else 1, padding=0)
        self.set_appearance(False)

    def set_units(self, units):
        self.units = units
        if not self.percent:
            axis = self.getPlotItem().getAxis("left")
            axis.units = units
            axis.picture = None  # AxisItem caches the tick labels as a QPicture.
            axis.update()

    def set_appearance(self, light):
        self.light = light
        plot = self.getPlotItem()
        ink = "#514139" if light else SECONDARY
        plot.setLabel("left", "Utilization (%)" if self.percent else "Throughput", color=ink)
        plot.setLabel("bottom", "Seconds relative to latest sample", color=ink)
        plot.getAxis("left").setWidth(66 if self.percent else 112)
        for edge in ("left", "bottom"):
            axis = plot.getAxis(edge)
            axis.setTextPen(ink)
            axis.setPen(rgba(NAVY if light else IVORY, .42))
            axis.setTickFont(self.font())
        self.cursor.setPen(pg.mkPen(rgba(NAVY if light else IVORY, .4)))
        for key, _, color in self.series:
            self.curves[key].setPen(pg.mkPen(series_color(color, light), width=1.8))

    def refresh(self, histories, now, seconds):
        self.samples = {key: histories[key].recent(now, seconds) for key, _, _ in self.series}
        if self.seconds != seconds:
            self.getPlotItem().setXRange(-seconds, 0, padding=0)
            self.seconds = seconds
        maximum = 100 if self.percent else max(1, max(
            (value for points in self.samples.values() for _, value in points if value is not None),
            default=0,
        ) * 1.15)
        if not self.percent:
            self.getPlotItem().setYRange(0, maximum, padding=0)
        for key, _, color in self.series:
            points = self.samples[key]
            ages = [age for age, _ in points]
            values = [math.nan if value is None else value for _, value in points]
            color = series_color(color, self.light)
            fill = QLinearGradient(0, 0, 0, maximum)
            fill.setColorAt(0, rgba(color, .015))
            fill.setColorAt(1, rgba(color, .19))
            self.curves[key].setData(ages, values, fillBrush=QBrush(fill))

    def readings_at(self, age):
        # Both series on each plot share one sample clock.
        points = self.samples.get(self.series[0][0], ())
        if not points:
            return None
        stamps = [stamp for stamp, _ in points]
        if not stamps[0] - .5 <= age <= stamps[-1] + .5:
            return None
        right = min(bisect_left(stamps, age), len(stamps) - 1)
        left = max(0, right - 1)
        index = min((left, right), key=lambda i: abs(stamps[i] - age))
        return stamps[index], [(label, self.samples[key][index][1]) for key, label, _ in self.series]

    def inspect(self, position):
        view = self.getPlotItem().getViewBox()
        reading = self.readings_at(view.mapSceneToView(position).x()) if view.sceneBoundingRect().contains(position) else None
        if reading is None:
            self.cursor.hide()
            QToolTip.hideText()
            return
        age, values = reading
        self.cursor.setValue(age)
        self.cursor.show()
        lines = [f"{-age:.1f}s before latest sample"]
        for label, value in values:
            if value is None:
                display = "Unavailable"
            else:
                display = f"{value:.1f}%" if self.percent else rate(value, self.units)
            lines.append(f"{label}  {display}")
        QToolTip.showText(self.mapToGlobal(self.mapFromScene(position)), "\n".join(lines), self)

    def leaveEvent(self, event):
        self.cursor.hide()
        QToolTip.hideText()
        super().leaveEvent(event)
