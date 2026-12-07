from PySide6.QtCore import Qt
from PySide6.QtWidgets import QHeaderView, QLabel, QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget

from ui.charts import PerformancePlot
from ui.formatting import size
from ui.theme import GlassPanel


class StoragePage(QWidget):
    def __init__(self):
        super().__init__()
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        self.units = "decimal"
        self.disks = None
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

    def set_units(self, units):
        self.units = units
        self.update_disks(self.disks)

    def update_disks(self, disks):
        self.disks = disks
        self.table.setRowCount(len(disks or ()))
        for row, disk in enumerate(disks or ()):
            values = (disk.mount, disk.filesystem or "Unavailable", size(disk.used, self.units), size(disk.total, self.units))
            for column, value in enumerate(values):
                self.table.setItem(row, column, QTableWidgetItem(value))
        if disks is None:
            self.status.setText("Volume list unavailable")
        elif not disks:
            self.status.setText("No local volumes reported")
        else:
            self.status.setText(f"{len(disks):,} local volumes")


class SystemPage(GlassPanel):
    def __init__(self):
        super().__init__()
        self.details = QLabel("Waiting for system information")
        self.details.setWordWrap(True)
        self.details.setTextFormat(Qt.TextFormat.PlainText)
        self.details.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 20, 20, 20)
        layout.addWidget(self.details)
        self.memory = QLabel("Memory capacity · Unavailable")
        layout.addWidget(self.memory)
        layout.addStretch()

    def update_information(self, information):
        self.details.setText("\n\n".join(
            f"{name}  ·  {value if value is not None else 'Unavailable'}"
            for name, value in information.items()
        ))

    def update_memory(self, total, units):
        self.memory.setText(f"Memory capacity  ·  {size(total, units)}")


class MetricPage(GlassPanel):
    """A focused view of one subsystem, fed by the dashboard's shared history."""

    def __init__(self, series, percent):
        super().__init__()
        self.plot = PerformancePlot(series, percent=percent)
        self.reading = QLabel("Waiting for readings")
        self.reading.setWordWrap(True)
        self.reading.setTextFormat(Qt.TextFormat.PlainText)
        self.reading.setObjectName("sectionTitle")
        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 15, 16, 15)
        layout.addWidget(self.reading)
        layout.addWidget(self.plot, 1)

    def set_appearance(self, glass, light):
        super().set_appearance(glass, light)
        self.plot.set_appearance(light)
