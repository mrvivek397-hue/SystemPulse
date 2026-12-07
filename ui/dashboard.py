"""Dashboard cards and charts backed by the existing monitoring snapshots."""
from time import monotonic

from PySide6.QtCore import QSize, Qt
from PySide6.QtWidgets import (
    QBoxLayout, QButtonGroup, QFrame, QGridLayout, QHBoxLayout, QLabel, QPushButton, QSizePolicy,
    QStackedWidget, QVBoxLayout, QWidget,
)

from ui.charts import History, PerformancePlot, Sparkline, series_color
from ui.formatting import rate, size, uptime
from ui.theme import AMBER, COPPER, CRITICAL, IVORY, NAVY, ORANGE, SECONDARY, GlassPanel, icon

RESOURCE_SERIES = (("cpu", "CPU", IVORY), ("memory", "Memory", AMBER))
NETWORK_SERIES = (("download", "Download", ORANGE), ("upload", "Upload", "#D88964"))


def label(text="", *, name=None, muted=False, small=False):
    widget = QLabel(text)
    widget.setTextFormat(Qt.TextFormat.PlainText)
    if name:
        widget.setObjectName(name)
    if muted:
        widget.setProperty("muted", True)
    if small:
        widget.setProperty("small", True)
    return widget


def symbol(name, color=SECONDARY, pixels=17):
    widget = QLabel()
    widget.setPixmap(icon(name, color).pixmap(QSize(pixels, pixels), widget.devicePixelRatioF()))
    widget.setFixedSize(pixels, pixels)
    return widget


class MetricCard(GlassPanel):
    def __init__(self, name, glyph, color, *, throughput=False, feature=False):
        super().__init__(feature=feature)
        self.setProperty("feature", feature)
        self.accent = color
        self.glyph = glyph
        self.setMinimumHeight(136)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(18, 14, 16, 12)
        layout.setSpacing(4)
        header = QHBoxLayout()
        header.setSpacing(9)
        self.glyph_label = symbol(glyph, color, 23)
        header.addWidget(self.glyph_label)
        header.addWidget(label(name), 1)
        layout.addLayout(header)
        self.value = label("—", name="networkValue" if throughput else "metricValue")
        self.unit = label("", small=True) if throughput else None
        self.detail = label("Waiting for readings", muted=True, small=True)
        self.detail.setWordWrap(True)
        self.sparkline = Sparkline(color, percent=not throughput)
        readings = QHBoxLayout()
        readings.setSpacing(5)
        readings.addWidget(self.value)
        if self.unit is not None:
            readings.addWidget(self.unit, 0, Qt.AlignmentFlag.AlignBaseline)
        readings.addStretch()
        readings.addWidget(self.sparkline, 2)
        layout.addLayout(readings, 1)
        layout.addWidget(self.detail)
        self.setProperty("warmPanel", True)

    def set_appearance(self, glass, light):
        super().set_appearance(glass, light)
        color = NAVY if self.feature else series_color(self.accent, light)
        self.glyph_label.setPixmap(icon(self.glyph, color).pixmap(QSize(23, 23), self.devicePixelRatioF()))
        self.sparkline.color = COPPER if self.feature else color
        self.sparkline.update()

    def set_reading(self, value, detail):
        text = value if value is not None else "—"
        if self.unit is not None:
            text, _, unit = text.partition(" ")
            self.unit.setText(unit)
        self.value.setText(text)
        self.value.setAccessibleName(value or "Unavailable")
        self.detail.setText(detail)


class SystemSummary(GlassPanel):
    def __init__(self):
        super().__init__()
        self.setProperty("warmPanel", True)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(18, 13, 18, 14)
        layout.setSpacing(9)
        identity = QHBoxLayout()
        identity.addWidget(symbol("monitor", COPPER, 20))
        self.identity = label("Waiting for system information")
        self.identity.setWordWrap(True)
        identity.addWidget(self.identity, 1)
        layout.addLayout(identity)
        line = QFrame()
        line.setFixedHeight(1)
        line.setStyleSheet("background: rgba(196, 119, 80, 90);")
        layout.addWidget(line)
        stats = QGridLayout()
        stats.setVerticalSpacing(8)
        stats.setHorizontalSpacing(16)
        self.uptime = self.add_stat(stats, 0, 0, "clock-3", "Uptime")
        self.battery = self.add_stat(stats, 0, 1, "battery", "Battery")
        self.download = self.add_stat(stats, 1, 0, "arrow-down", "Download")
        self.upload = self.add_stat(stats, 1, 1, "arrow-up", "Upload")
        stats.setColumnStretch(0, 1)
        stats.setColumnStretch(1, 1)
        layout.addLayout(stats, 1)

    @staticmethod
    def add_stat(grid, row, column, glyph, title):
        content = QVBoxLayout()
        content.setSpacing(2)
        header = QHBoxLayout()
        header.setSpacing(6)
        header.addWidget(symbol(glyph, COPPER))
        header.addWidget(label(title, muted=True, small=True), 1)
        content.addLayout(header)
        reading = label("—", name="statusValue")
        reading.setWordWrap(True)
        content.addWidget(reading)
        grid.addLayout(content, row, column)
        return reading

    def set_information(self, information):
        identity = (information.get("Platform") or information.get("Operating system"),
                    information.get("Computer"), information.get("Processor") or information.get("Architecture"))
        self.identity.setText("  ·  ".join(value for value in identity if value) or "System information unavailable")

    def update_status(self, sample, units):
        battery = sample.battery
        if battery is None:
            self.battery.setText("Unavailable")
        else:
            power = {True: "Plugged in", False: "On battery", None: "Power status unavailable"}
            status = power[battery.plugged_in]
            if battery.charging:
                status = "Charging"
            elif battery.charging is False and battery.plugged_in:
                status = "Plugged in · not charging"
            percentage = "Percentage unavailable" if battery.percent is None else f"{battery.percent:.0f}%"
            self.battery.setText(f"{percentage} · {status}")
        sent, received = sample.network or (None, None)
        self.download.setText(rate(received, units))
        self.upload.setText(rate(sent, units))
        self.uptime.setText(uptime(sample.uptime))


class ChartPanel(GlassPanel):
    def __init__(self, on_change):
        super().__init__()
        self.seconds = 60
        self.on_change = on_change
        self.light = False
        self.latest = {}
        self.units = "decimal"
        self.setProperty("warmPanel", True)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 14, 16, 12)
        layout.setSpacing(7)

        self.header = QBoxLayout(QBoxLayout.Direction.LeftToRight)
        self.header.addWidget(label("System Activity", name="sectionTitle"), 1)
        self.controls = QBoxLayout(QBoxLayout.Direction.LeftToRight)
        self.controls.setSpacing(4)
        views = QHBoxLayout()
        self.views = self.add_choices(views, (("CPU && memory", 0), ("Network", 1)), self.change_view)
        views.addStretch()
        self.controls.addLayout(views)
        ranges = QHBoxLayout()
        self.ranges = self.add_choices(ranges, (("60 seconds", 60), ("5 minutes", 300)), self.change_range)
        ranges.addStretch()
        self.controls.addLayout(ranges)
        self.header.addLayout(self.controls)
        layout.addLayout(self.header)

        self.plot_pages = QStackedWidget()
        self.plot_pages.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Ignored)
        self.plot_pages.setMinimumHeight(245)
        self.resource_plot = PerformancePlot(RESOURCE_SERIES, percent=True)
        self.network_plot = PerformancePlot(NETWORK_SERIES, percent=False)
        self.plot_pages.addWidget(self.resource_plot)
        self.plot_pages.addWidget(self.network_plot)
        layout.addWidget(self.plot_pages, 1)
        self.legend = label(small=True)
        self.legend.setTextFormat(Qt.TextFormat.RichText)
        self.legend.setWordWrap(True)
        layout.addWidget(self.legend)
        self.update_legend(0)

    def add_choices(self, layout, choices, callback):
        group = QButtonGroup(self)
        for index, (title, key) in enumerate(choices):
            button = QPushButton(title)
            button.setCheckable(True)
            button.setChecked(index == 0)
            group.addButton(button, key)
            layout.addWidget(button)
        group.idClicked.connect(callback)
        return group

    def update_legend(self, index):
        series = RESOURCE_SERIES if index == 0 else NETWORK_SERIES
        items = []
        for key, name, color in series:
            value = self.latest.get(key)
            rendered = "—" if value is None else f"{value:.1f}%" if index == 0 else rate(value, self.units)
            items.append(f'<span style="color:{series_color(color, self.light)}">●</span> {name} {rendered}')
        if index == 0:
            items.extend([f'<span style="color:{series_color(AMBER, self.light)}">—</span> 80% high',
                          f'<span style="color:{CRITICAL}">—</span> 90% critical'])
        self.legend.setText("&nbsp;&nbsp;&nbsp; ".join(items))

    def reflow(self):
        row_width = sum(button.sizeHint().width() for group in (self.views, self.ranges)
                        for button in group.buttons()) + 56
        self.header.setDirection(QBoxLayout.Direction.TopToBottom if self.width() < row_width + 195
                                 else QBoxLayout.Direction.LeftToRight)
        self.controls.setDirection(QBoxLayout.Direction.TopToBottom if self.width() < row_width
                                   else QBoxLayout.Direction.LeftToRight)

    def resizeEvent(self, event):
        self.reflow()
        super().resizeEvent(event)

    def set_appearance(self, glass, light):
        super().set_appearance(glass, light)
        self.light = light
        for plot in (self.resource_plot, self.network_plot):
            plot.set_appearance(light)
        self.update_legend(self.plot_pages.currentIndex())

    def change_view(self, index):
        self.plot_pages.setCurrentIndex(index)
        self.update_legend(index)
        self.on_change()

    def change_range(self, seconds):
        self.seconds = seconds
        self.on_change()

    def refresh(self, histories, now):
        self.latest = {key: history.samples[-1][1] for key, history in histories.items() if history.samples}
        self.plot_pages.currentWidget().refresh(histories, now, self.seconds)
        self.update_legend(self.plot_pages.currentIndex())


class Dashboard(QWidget):
    def __init__(self):
        super().__init__()
        self.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        self.latest_timestamp = None
        self.latest_sample = None
        self.disks = None
        self.units = "decimal"
        self.histories = {key: History() for key in ("cpu", "memory", "storage", "download", "upload")}
        self.layout_mode = None
        self.layout = QVBoxLayout(self)
        self.layout.setContentsMargins(1, 0, 1, 2)
        self.layout.setSpacing(15)
        self.hero_area = QWidget()
        intro = QVBoxLayout(self.hero_area)
        intro.setContentsMargins(9, 2, 8, 0)
        intro.setSpacing(9)
        self.hero = label("Your system,\nin real time.", name="hero")
        self.hero.setWordWrap(True)
        self.hero.setAccessibleName("Your system, in real time.")
        intro.addWidget(self.hero)
        subtitle = label("Live system performance, resources and health.", muted=True)
        subtitle.setWordWrap(True)
        intro.addWidget(subtitle)
        intro.addStretch()
        self.accent_line = QFrame()
        self.accent_line.setFixedSize(88, 4)
        self.accent_line.setStyleSheet("background: #F5A15C; border-radius: 2px;")
        intro.addWidget(self.accent_line)
        intro.addSpacing(5)
        self.top_grid = QGridLayout()
        self.top_grid.setSpacing(14)
        self.layout.addLayout(self.top_grid)
        self.summary = SystemSummary()
        self.card_grid = QGridLayout()
        self.card_grid.setSpacing(12)
        self.layout.addLayout(self.card_grid)
        self.cards = {
            "cpu": MetricCard("CPU usage", "cpu", IVORY, feature=True),
            "memory": MetricCard("Memory", "memory-stick", AMBER),
            "storage": MetricCard("Storage", "hard-drive", AMBER),
            "download": MetricCard("Network", "wifi", ORANGE, throughput=True),
        }
        self.chart = ChartPanel(self.refresh_plot)
        self.layout.addWidget(self.chart, 1)
        self.set_layout_mode(False, False)

    def set_layout_mode(self, compact_cards, compact_panels):
        mode = (compact_cards, compact_panels)
        if self.layout_mode == mode:
            return
        self.layout_mode = mode
        columns = 2 if compact_cards else 4
        self.hero.setProperty("compact", compact_cards)
        self.hero.style().unpolish(self.hero)
        self.hero.style().polish(self.hero)
        self.hero.updateGeometry()
        for index, card in enumerate(self.cards.values()):
            self.card_grid.addWidget(card, index // columns, index % columns)
        for column in range(4):
            self.card_grid.setColumnStretch(column, int(column < columns))
        self.hero_area.setMinimumHeight(194 if not compact_panels else 0)
        self.top_grid.addWidget(self.hero_area, 0, 0)
        self.top_grid.addWidget(self.summary, 1 if compact_panels else 0, 0 if compact_panels else 1)
        self.top_grid.setColumnStretch(0, 1)
        self.top_grid.setColumnStretch(1, int(not compact_panels))

    def reflow(self):
        large_text = max(0, self.font().pixelSize() - 14)
        self.set_layout_mode(self.width() < 880 + 16 * large_text, self.width() < 710 + 8 * large_text)

    def resizeEvent(self, event):
        self.reflow()
        super().resizeEvent(event)

    def update_metrics(self, sample):
        self.latest_sample = sample
        self.latest_timestamp = sample.timestamp
        memory = sample.memory
        sent, received = sample.network if sample.network is not None else (None, None)
        readings = {
            "cpu": sample.cpu, "memory": memory.percent if memory else None,
            "download": received, "upload": sent,
        }
        for key, value in readings.items():
            self.histories[key].append(sample.timestamp, value)
        self.render_metrics()
        if self.isVisible():
            self.refresh_plot()

    def showEvent(self, event):
        super().showEvent(event)
        self.refresh_plot()

    def render_metrics(self):
        sample = self.latest_sample
        if sample is None:
            return
        memory = sample.memory
        sent, received = sample.network or (None, None)
        self.cards["cpu"].set_reading(
            None if sample.cpu is None else f"{sample.cpu:.1f}%",
            "Overall utilization" if sample.cpu is not None else "CPU reading unavailable",
        )
        self.cards["memory"].set_reading(
            f"{memory.percent:.1f}%" if memory else None,
            f"{size(memory.available, self.units)} of {size(memory.total, self.units)} free" if memory else "Memory reading unavailable",
        )
        self.cards["download"].set_reading(
            rate(received, self.units) if received is not None else None,
            f"Download · Upload {rate(sent, self.units)}" if sent is not None else "Waiting for consecutive readings",
        )
        self.summary.update_status(sample, self.units)

    def update_disks(self, disks):
        self.disks = disks
        self.render_disks(record=True)

    def render_disks(self, record=False):
        disks = self.disks
        readable = [disk for disk in (disks or ()) if disk.used is not None and disk.total]
        total = sum(disk.total for disk in readable)
        used = sum(disk.used for disk in readable)
        percent = 100 * used / total if total else None
        if record:
            self.histories["storage"].append(monotonic(), percent)
        detail = "No readable local volumes"
        if readable:
            detail = f"{size(used, self.units)} of {size(total, self.units)}"
            if len(readable) < len(disks):
                detail += " · readable only"
        elif disks is None:
            detail = "Storage reading unavailable"
        card = self.cards["storage"]
        card.set_reading(f"{percent:.1f}%" if percent is not None else None, detail)
        card.sparkline.set_samples(self.histories["storage"].recent(monotonic(), 60))

    def set_units(self, units):
        self.units = units
        self.chart.units = units
        self.chart.network_plot.set_units(units)
        self.render_metrics()
        if self.disks is not None:
            self.render_disks()
        self.refresh_plot()

    def refresh_plot(self):
        if self.latest_timestamp is None:
            # Make switching the range work even before the first sample arrives.
            self.chart.refresh(self.histories, monotonic())
            return
        for key, card in self.cards.items():
            now = monotonic() if key == "storage" else self.latest_timestamp
            card.sparkline.set_samples(self.histories[key].recent(now, 60))
        self.chart.refresh(self.histories, self.latest_timestamp)
