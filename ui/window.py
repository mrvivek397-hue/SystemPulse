from collections import deque
import math

from PySide6.QtCore import QEasingCurve, Qt, QVariantAnimation
from PySide6.QtWidgets import (
    QButtonGroup, QFrame, QGridLayout, QHBoxLayout, QHeaderView, QLabel,
    QMainWindow, QPushButton, QStackedWidget, QTableWidget, QTableWidgetItem,
    QVBoxLayout, QWidget,
)

import pyqtgraph as pg

from ui.formatting import size, uptime
from ui.processes import ProcessesPage
from ui.worker import MonitoringThread


class MetricCard(QFrame):
    def __init__(self, name):
        super().__init__()
        self.setObjectName("card")
        layout = QVBoxLayout(self)
        label = QLabel(name)
        label.setProperty("muted", True)
        self.value = QLabel("—")
        self.value.setObjectName("metricValue")
        self.detail = QLabel("Collecting…")
        self.detail.setProperty("muted", True)
        self.detail.setWordWrap(True)
        layout.addWidget(label)
        layout.addWidget(self.value)
        layout.addWidget(self.detail)

    def update_value(self, value, detail=""):
        self.value.setText(value)
        self.detail.setText(detail)


class PerformanceGraph(pg.PlotWidget):
    def __init__(self, title, color):
        super().__init__(background="#20252a")
        self.setMinimumHeight(200)
        self.setAccessibleName(title)
        plot = self.getPlotItem()
        plot.setTitle(title, color="#e6ece9", size="12pt")
        plot.setLabel("bottom", "Seconds ago", color="#aab7b1")
        plot.setLabel("left", "Usage", units="%", color="#aab7b1")
        plot.setMouseEnabled(x=False, y=False)
        plot.setMenuEnabled(False)
        plot.hideButtons()
        plot.setRange(xRange=(0, 60), yRange=(0, 100), padding=0)
        plot.invertX(True)
        plot.showGrid(x=True, y=True, alpha=0.16)
        for side in ("left", "bottom"):
            plot.getAxis(side).setTextPen("#aab7b1")
        self.curve = plot.plot(pen=pg.mkPen(color, width=2), connect="finite")
        self.history = deque()

    def append(self, timestamp, value):
        self.history.append((timestamp, math.nan if value is None else value))
        while self.history[0][0] < timestamp - 60:
            self.history.popleft()
        self.curve.setData(
            [timestamp - sample_time for sample_time, _ in self.history],
            [reading for _, reading in self.history],
        )


class Dashboard(QWidget):
    def __init__(self):
        super().__init__()
        layout = QGridLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(12)
        names = ("CPU usage", "Memory usage", "Battery", "Download", "Upload", "Uptime")
        self.cards = [MetricCard(name) for name in names]
        for index, card in enumerate(self.cards):
            layout.addWidget(card, index // 3, index % 3)
        for column in range(3):
            layout.setColumnStretch(column, 1)
        self.cpu_graph = PerformanceGraph("CPU history", "#39dca0")
        self.ram_graph = PerformanceGraph("Memory history", "#8de4c5")
        layout.addWidget(self.cpu_graph, 2, 0, 1, 3)
        layout.addWidget(self.ram_graph, 3, 0, 1, 3)
        layout.setRowStretch(2, 1)
        layout.setRowStretch(3, 1)

    def update_metrics(self, sample):
        cpu, memory, battery, download, upload, elapsed = self.cards
        cpu.update_value(f"{sample.cpu:.1f}%" if sample.cpu is not None else "Unavailable", "Overall utilization")
        if sample.memory is None:
            memory.update_value("Unavailable")
        else:
            memory.update_value(f"{sample.memory.percent:.1f}%",
                                f"{size(sample.memory.available)} of {size(sample.memory.total)} available")
        if sample.battery is None:
            battery.update_value("Unavailable", "No battery data from the operating system")
        else:
            power = {True: "Plugged in", False: "On battery", None: "Power status unavailable"}
            status = power[sample.battery.plugged_in]
            if sample.battery.charging:
                status = "Charging"
            elif sample.battery.charging is False and sample.battery.plugged_in:
                status = "Plugged in · not charging"
            battery.update_value(f"{sample.battery.percent:.0f}%", status)
        if sample.network is None:
            download.update_value("Unavailable", "Waiting for consecutive readings")
            upload.update_value("Unavailable", "Waiting for consecutive readings")
        else:
            sent, received = sample.network
            download.update_value(f"{size(received)}/s", "Across network interfaces")
            upload.update_value(f"{size(sent)}/s", "Across network interfaces")
        elapsed.update_value(uptime(sample.uptime), "Since the last system boot")
        self.cpu_graph.append(sample.timestamp, sample.cpu)
        self.ram_graph.append(sample.timestamp, sample.memory.percent if sample.memory else None)


class StoragePage(QWidget):
    def __init__(self):
        super().__init__()
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        self.status = QLabel("Collecting volumes…")
        self.status.setProperty("muted", True)
        self.table = QTableWidget(0, 4)
        self.table.setHorizontalHeaderLabels(("Volume", "Filesystem", "Used", "Capacity"))
        self.table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.table.setAlternatingRowColors(True)
        self.table.verticalHeader().hide()
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        layout.addWidget(self.table)
        layout.addWidget(self.status)

    def update_disks(self, disks):
        self.table.setRowCount(len(disks or ()))
        for row, disk in enumerate(disks or ()):
            values = (disk.mount, disk.filesystem or "Unavailable", size(disk.used), size(disk.total))
            for column, value in enumerate(values):
                self.table.setItem(row, column, QTableWidgetItem(value))
        if disks is None:
            self.status.setText("Volume list unavailable")
        elif not disks:
            self.status.setText("No local volumes reported")
        else:
            self.status.setText(f"{len(disks):,} local volumes")


class SystemPage(QWidget):
    def __init__(self):
        super().__init__()
        self.details = QLabel("Collecting system information…")
        self.details.setWordWrap(True)
        self.details.setTextFormat(Qt.TextFormat.PlainText)
        self.details.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(self.details)
        layout.addStretch()

    def update_information(self, information):
        self.details.setText("\n\n".join(
            f"{name}  ·  {value if value is not None else 'Unavailable'}"
            for name, value in information.items()
        ))


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("SystemPulse")
        self.setMinimumSize(795, 710)
        self.resize(1080, 820)
        self.closing = False
        shell = QWidget()
        self.setCentralWidget(shell)
        layout = QHBoxLayout(shell)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        sidebar = QFrame()
        sidebar.setObjectName("sidebar")
        sidebar.setFixedWidth(176)
        navigation = QVBoxLayout(sidebar)
        navigation.setContentsMargins(12, 18, 12, 18)
        navigation.setSpacing(8)
        toggle = QPushButton("☰   SystemPulse")
        toggle.setAccessibleName("Collapse sidebar")
        navigation.addWidget(toggle)

        content = QWidget()
        content_layout = QVBoxLayout(content)
        content_layout.setContentsMargins(22, 18, 22, 20)
        content_layout.setSpacing(12)
        self.heading = QLabel("Dashboard")
        self.heading.setObjectName("heading")
        self.pages = QStackedWidget()
        content_layout.addWidget(self.heading)
        content_layout.addWidget(self.pages, 1)
        layout.addWidget(sidebar)
        layout.addWidget(content, 1)

        self.dashboard = Dashboard()
        self.processes = ProcessesPage()
        self.storage = StoragePage()
        self.system = SystemPage()
        sections = (
            ("Dashboard", self.style().StandardPixmap.SP_ComputerIcon, self.dashboard),
            ("Processes", self.style().StandardPixmap.SP_FileDialogDetailedView, self.processes),
            ("Storage", self.style().StandardPixmap.SP_DriveHDIcon, self.storage),
            ("System", self.style().StandardPixmap.SP_MessageBoxInformation, self.system),
        )
        group = QButtonGroup(self)
        buttons = []
        for index, (name, icon, page) in enumerate(sections):
            button = QPushButton(name)
            button.setIcon(self.style().standardIcon(icon))
            button.setAccessibleName(name)
            button.setToolTip(name)
            button.setCheckable(True)
            navigation.addWidget(button)
            group.addButton(button, index)
            buttons.append(button)
            self.pages.addWidget(page)
        buttons[0].setChecked(True)
        navigation.addStretch()
        group.idClicked.connect(self.pages.setCurrentIndex)
        self.pages.currentChanged.connect(lambda index: self.heading.setText(sections[index][0]))

        self.sidebar_animation = QVariantAnimation(self)
        self.sidebar_animation.valueChanged.connect(sidebar.setFixedWidth)
        self.sidebar_animation.setDuration(170)
        self.sidebar_animation.setEasingCurve(QEasingCurve.Type.InOutCubic)

        def restore_navigation_labels():
            if not toggle.isChecked():
                for button, section in zip(buttons, sections):
                    button.setText(section[0])

        self.sidebar_animation.finished.connect(restore_navigation_labels)

        def toggle_sidebar(collapsed):
            self.sidebar_animation.stop()
            toggle.setText("☰" if collapsed else "☰   SystemPulse")
            toggle.setAccessibleName("Expand sidebar" if collapsed else "Collapse sidebar")
            if collapsed:
                for button in buttons:
                    button.setText("")
            self.sidebar_animation.setStartValue(sidebar.width())
            self.sidebar_animation.setEndValue(60 if collapsed else 176)
            self.sidebar_animation.start()

        toggle.setCheckable(True)
        toggle.toggled.connect(toggle_sidebar)
        self.worker = MonitoringThread(self)
        self.worker.metrics_updated.connect(self.dashboard.update_metrics)
        self.worker.inventory_updated.connect(self.update_inventory)
        self.worker.system_updated.connect(self.system.update_information)
        self.worker.finished.connect(self.close_after_sampling)
        self.worker.start()

    def update_inventory(self, disks, processes):
        self.storage.update_disks(disks)
        self.processes.update_processes(processes)

    def close_after_sampling(self):
        if self.closing:
            self.close()

    def closeEvent(self, event):
        if self.worker.isRunning():
            self.closing = True
            self.worker.stop()
            self.heading.setText("Closing…")
            event.ignore()
        else:
            super().closeEvent(event)
