"""Dashboard cards and charts backed by the existing monitoring snapshots."""
from time import monotonic

from PySide6.QtCore import QSize, Qt
from PySide6.QtWidgets import (
    QButtonGroup, QGridLayout, QHBoxLayout, QLabel, QPushButton, QSizePolicy,
    QStackedWidget, QVBoxLayout, QWidget,
)

from ui.charts import History, PerformancePlot, Sparkline
from ui.formatting import size, uptime
from ui.theme import CPU, MEMORY, PEACH, SECONDARY, STORAGE, GlassPanel, icon

RESOURCE_SERIES = (("cpu", "CPU", CPU), ("memory", "Memory", MEMORY))
NETWORK_SERIES = (("download", "Download", PEACH), ("upload", "Upload", "#E8CAAC"))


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
    def __init__(self, name, glyph, color, *, throughput=False):
        super().__init__()
        layout = QVBoxLayout(self)
        layout.setContentsMargins(17, 15, 17, 12)
        layout.setSpacing(4)
        header = QHBoxLayout()
        header.setSpacing(8)
        header.addWidget(symbol(glyph, color))
        header.addWidget(label(name, muted=True), 1)
        layout.addLayout(header)
        self.value = label("—", name="networkValue" if throughput else "metricValue")
        self.value.setStyleSheet(f"color: {color};")
        self.unit = label("", muted=True, small=True) if throughput else None
        self.detail = label("Waiting for readings", muted=True, small=True)
        self.detail.setWordWrap(True)
        self.detail.setMinimumHeight(34)
        self.sparkline = Sparkline(color, percent=not throughput)
        readings = QHBoxLayout()
        readings.setSpacing(5)
        readings.addWidget(self.value)
        if self.unit is not None:
            readings.addWidget(self.unit, 0, Qt.AlignmentFlag.AlignBaseline)
        readings.addStretch()
        layout.addLayout(readings)
        layout.addWidget(self.detail)
        layout.addStretch()
        layout.addWidget(self.sparkline)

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
        layout = QVBoxLayout(self)
        layout.setContentsMargins(18, 17, 18, 18)
        layout.setSpacing(14)
        layout.addWidget(label("System at a glance", name="sectionTitle"))
        self.name = label("Waiting for system information", muted=True)
        self.os = label("", muted=True, small=True)
        for item in (self.name, self.os):
            item.setWordWrap(True)
            layout.addWidget(item)
        self.battery = self.add_stat(layout, "battery", "Battery")
        self.uptime = self.add_stat(layout, "clock-3", "Uptime")
        layout.addStretch()

    @staticmethod
    def add_stat(layout, glyph, title):
        row = QHBoxLayout()
        row.setSpacing(9)
        row.addWidget(symbol(glyph, PEACH), 0, Qt.AlignmentFlag.AlignTop)
        content = QVBoxLayout()
        content.setSpacing(3)
        content.addWidget(label(title, muted=True, small=True))
        reading = label("Waiting for reading", name="statusValue")
        reading.setWordWrap(True)
        content.addWidget(reading)
        row.addLayout(content, 1)
        layout.addLayout(row)
        return reading

    def set_information(self, information):
        self.name.setText(information.get("Computer") or "Computer name unavailable")
        os = information.get("Operating system") or "Operating system unavailable"
        architecture = information.get("Architecture")
        self.os.setText(f"{os} · {architecture}" if architecture else os)

    def update_status(self, sample):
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
            self.battery.setText(f"{battery.percent:.0f}% · {status}")
        self.uptime.setText(uptime(sample.uptime))


class ChartPanel(GlassPanel):
    def __init__(self, on_change):
        super().__init__()
        self.seconds = 60
        self.on_change = on_change
        self.setMinimumWidth(340)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 14, 16, 12)
        layout.setSpacing(7)

        self.title = label("Performance history", name="sectionTitle")
        layout.addWidget(self.title)
        controls = QHBoxLayout()
        controls.setSpacing(4)
        self.views = self.add_choices(controls, (("CPU && memory", 0), ("Network", 1)), self.change_view)
        controls.addStretch()
        self.ranges = self.add_choices(controls, (("60 sec", 60), ("5 min", 300)), self.change_range)
        layout.addLayout(controls)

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
        items = [f'<span style="color:{color}">●</span> {name}' for _, name, color in series]
        if index == 0:
            items.extend(['<span style="color:#F4C37B">—</span> 80% high',
                          '<span style="color:#FF786E">—</span> 90% critical'])
        self.legend.setText("&nbsp;&nbsp;&nbsp; ".join(items))

    def change_view(self, index):
        self.plot_pages.setCurrentIndex(index)
        self.update_legend(index)
        self.on_change()

    def change_range(self, seconds):
        self.seconds = seconds
        self.on_change()

    def refresh(self, histories, now):
        self.plot_pages.currentWidget().refresh(histories, now, self.seconds)


class Dashboard(QWidget):
    def __init__(self):
        super().__init__()
        self.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        self.latest_timestamp = None
        self.histories = {key: History() for key in ("cpu", "memory", "storage", "download", "upload")}
        self.layout_mode = None
        self.layout = QVBoxLayout(self)
        self.layout.setContentsMargins(1, 0, 1, 2)
        self.layout.setSpacing(15)
        self.hero = label("Your system, in real time.", name="hero")
        self.hero.setWordWrap(True)
        self.layout.addWidget(self.hero)
        self.card_grid = QGridLayout()
        self.card_grid.setSpacing(12)
        self.layout.addLayout(self.card_grid)
        self.cards = {
            "cpu": MetricCard("CPU usage", "cpu", CPU),
            "memory": MetricCard("Memory", "memory-stick", MEMORY),
            "storage": MetricCard("Storage", "hard-drive", STORAGE),
            "download": MetricCard("Network", "arrow-down-up", PEACH, throughput=True),
        }
        self.lower_grid = QGridLayout()
        self.lower_grid.setSpacing(12)
        self.layout.addLayout(self.lower_grid, 1)
        self.chart = ChartPanel(self.refresh_plot)
        self.summary = SystemSummary()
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
        self.lower_grid.addWidget(self.chart, 0, 0)
        self.lower_grid.addWidget(self.summary, 1 if compact_panels else 0, 0 if compact_panels else 1)
        self.lower_grid.setColumnStretch(0, 3)
        self.lower_grid.setColumnStretch(1, int(not compact_panels))

    def resizeEvent(self, event):
        width = event.size().width()
        self.set_layout_mode(width < 840, width < 745)
        super().resizeEvent(event)

    def update_metrics(self, sample):
        self.latest_timestamp = sample.timestamp
        memory = sample.memory
        sent, received = sample.network if sample.network is not None else (None, None)
        readings = {
            "cpu": sample.cpu, "memory": memory.percent if memory else None,
            "download": received, "upload": sent,
        }
        for key, value in readings.items():
            self.histories[key].append(sample.timestamp, value)
        self.cards["cpu"].set_reading(
            None if sample.cpu is None else f"{sample.cpu:.1f}%",
            "Overall utilization" if sample.cpu is not None else "CPU reading unavailable",
        )
        self.cards["memory"].set_reading(
            f"{memory.percent:.1f}%" if memory else None,
            f"{size(memory.available)} of {size(memory.total)} free" if memory else "Memory reading unavailable",
        )
        self.cards["download"].set_reading(
            f"{size(received)}/s" if received is not None else None,
            f"Download · Upload {size(sent)}/s" if sent is not None else "Waiting for consecutive readings",
        )
        self.summary.update_status(sample)
        self.refresh_plot()

    def update_disks(self, disks):
        readable = [disk for disk in (disks or ()) if disk.used is not None and disk.total]
        total = sum(disk.total for disk in readable)
        used = sum(disk.used for disk in readable)
        percent = 100 * used / total if total else None
        self.histories["storage"].append(monotonic(), percent)
        detail = "No readable local volumes"
        if readable:
            detail = f"{size(used)} of {size(total)}"
            if len(readable) < len(disks):
                detail += " · readable only"
        elif disks is None:
            detail = "Storage reading unavailable"
        card = self.cards["storage"]
        card.set_reading(f"{percent:.1f}%" if percent is not None else None, detail)
        card.sparkline.set_samples(self.histories["storage"].recent(monotonic(), 60))

    def refresh_plot(self):
        if self.latest_timestamp is None:
            # Make switching the range work even before the first sample arrives.
            self.chart.refresh(self.histories, monotonic())
            return
        for key, card in self.cards.items():
            now = monotonic() if key == "storage" else self.latest_timestamp
            card.sparkline.set_samples(self.histories[key].recent(now, 60))
        self.chart.refresh(self.histories, self.latest_timestamp)
