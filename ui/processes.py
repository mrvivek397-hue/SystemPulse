from PySide6.QtCore import QAbstractTableModel, QModelIndex, QSortFilterProxyModel, Qt
from PySide6.QtWidgets import QHeaderView, QLabel, QLineEdit, QTableView, QVBoxLayout, QWidget

from ui.formatting import size


class ProcessModel(QAbstractTableModel):
    headers = ("Name", "PID", "Resident memory")

    def __init__(self, parent=None):
        super().__init__(parent)
        self.rows = ()
        self.units = "decimal"

    def replace(self, rows):
        self.beginResetModel()
        self.rows = rows
        self.endResetModel()

    def set_units(self, units):
        self.units = units
        if self.rows:
            self.dataChanged.emit(self.index(0, 2), self.index(len(self.rows) - 1, 2),
                                  [Qt.ItemDataRole.DisplayRole])

    def rowCount(self, parent=QModelIndex()):
        return 0 if parent.isValid() else len(self.rows)

    def columnCount(self, parent=QModelIndex()):
        return 0 if parent.isValid() else len(self.headers)

    def headerData(self, section, orientation, role=Qt.ItemDataRole.DisplayRole):
        if orientation == Qt.Orientation.Horizontal and role == Qt.ItemDataRole.DisplayRole:
            return self.headers[section]
        return super().headerData(section, orientation, role)

    def data(self, index, role=Qt.ItemDataRole.DisplayRole):
        if not index.isValid():
            return None
        process = self.rows[index.row()]
        column = index.column()
        if role == Qt.ItemDataRole.DisplayRole:
            return (process.name or "Unavailable", str(process.pid), size(process.resident_memory, self.units))[column]
        if role == Qt.ItemDataRole.UserRole:
            return (
                (process.name or "").casefold(), process.pid,
                process.resident_memory if process.resident_memory is not None else -1,
            )[column]
        return None


class ProcessFilter(QSortFilterProxyModel):
    def filterAcceptsRow(self, row, parent):
        process = self.sourceModel().rows[row]
        pattern = self.filterRegularExpression()
        return pattern.match(process.name or "").hasMatch() or pattern.match(str(process.pid)).hasMatch()


class ProcessesPage(QWidget):
    def __init__(self):
        super().__init__()
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        self.search = QLineEdit()
        self.search.setPlaceholderText("Search by process name or PID")
        self.search.setAccessibleName("Search processes by name or PID")
        self.status = QLabel("Collecting processes…")
        self.status.setProperty("muted", True)
        self.model = ProcessModel(self)
        self.proxy = ProcessFilter(self)
        self.proxy.setSourceModel(self.model)
        self.proxy.setSortRole(Qt.ItemDataRole.UserRole)
        self.proxy.setFilterCaseSensitivity(Qt.CaseSensitivity.CaseInsensitive)
        self.search.textChanged.connect(lambda query: self.proxy.setFilterFixedString(query.strip()))

        self.table = QTableView()
        self.table.setModel(self.proxy)
        self.table.setAlternatingRowColors(True)
        self.table.setSortingEnabled(True)
        self.table.sortByColumn(0, Qt.SortOrder.AscendingOrder)
        self.table.verticalHeader().hide()
        self.table.verticalHeader().setDefaultSectionSize(32)
        self.table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        self.table.setColumnWidth(1, 100)
        self.table.setColumnWidth(2, 165)
        layout.addWidget(self.search)
        layout.addWidget(self.table, 1)
        layout.addWidget(self.status)

    def update_processes(self, rows):
        self.model.replace(rows or ())
        self.status.setText("Process list unavailable" if rows is None else f"{len(rows):,} running processes")
