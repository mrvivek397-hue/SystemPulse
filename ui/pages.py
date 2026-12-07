from PySide6.QtCore import Qt
from PySide6.QtWidgets import QHeaderView, QLabel, QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget

from ui.formatting import size
from ui.theme import GlassPanel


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
        layout.addStretch()

    def update_information(self, information):
        self.details.setText("\n\n".join(
            f"{name}  ·  {value if value is not None else 'Unavailable'}"
            for name, value in information.items()
        ))
