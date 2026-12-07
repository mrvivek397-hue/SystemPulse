import os
import time

import pytest
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QFrame, QPushButton

from core.metrics import Process
from ui.processes import ProcessesPage
from ui.window import MainWindow


@pytest.fixture(scope="module")
def app():
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    return QApplication.instance() or QApplication([])


def test_process_filter_and_numeric_sort(app):
    page = ProcessesPage()
    page.update_processes((
        Process(100, "Other.exe", 2048),
        Process(9, "Example[1].EXE", None),
        Process(20, "Example2.exe", 4096),
    ))
    page.table.sortByColumn(1, Qt.SortOrder.AscendingOrder)
    assert [page.proxy.index(row, 1).data() for row in range(3)] == ["9", "20", "100"]
    for query, expected_pid in (("EXAMPLE[1]", "9"), ("100", "100")):
        page.search.setText(query)
        assert page.proxy.rowCount() == 1
        assert page.proxy.index(0, 1).data() == expected_pid
    page.update_processes(None)
    assert page.proxy.rowCount() == 0
    assert page.status.text() == "Process list unavailable"
    page.close()


def test_window_receives_live_samples_and_shuts_down(app):
    window = MainWindow()
    samples = []
    window.worker.metrics_updated.connect(samples.append, Qt.ConnectionType.QueuedConnection)
    window.show()
    try:
        deadline = time.monotonic() + 8
        while len(samples) < 2 and time.monotonic() < deadline:
            QTest.qWait(25)
        assert len(samples) >= 2
        assert window.dashboard.cpu_graph.history
        assert window.dashboard.ram_graph.history
        assert window.processes.model.rowCount() > 0
        assert "Operating system" in window.system.details.text()
        sidebar = window.findChild(QFrame, "sidebar")
        toggle, _, processes, *_ = sidebar.findChildren(QPushButton)
        toggle.click()
        QTest.qWait(window.sidebar_animation.duration() + 50)
        assert sidebar.width() == 60
        processes.click()
        assert window.pages.currentWidget() is window.processes
        toggle.click()
        QTest.qWait(window.sidebar_animation.duration() + 50)
        assert sidebar.width() == 176
        assert processes.text() == "Processes"
    finally:
        window.close()
        assert window.worker.wait(8000)
        app.processEvents()
    assert not window.isVisible()
