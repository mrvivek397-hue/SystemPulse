import os
import time

import pytest
from PySide6.QtCore import QSettings, Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from core.metrics import Process
from ui.charts import History
from ui.dashboard import NETWORK_SERIES
from ui.processes import ProcessesPage
from ui.theme import GlassPanel, apply_theme
from ui.window import COLLAPSED_WIDTH, EXPANDED_WIDTH, MainWindow


@pytest.fixture(scope="module")
def app():
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    application = QApplication.instance() or QApplication([])
    apply_theme(application)
    return application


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


def test_window_receives_live_samples_and_shuts_down(app, tmp_path):
    settings = QSettings(str(tmp_path / "appearance.ini"), QSettings.Format.IniFormat)
    window = MainWindow(settings)
    samples = []
    window.worker.metrics_updated.connect(samples.append, Qt.ConnectionType.QueuedConnection)
    window.show()
    try:
        deadline = time.monotonic() + 8
        while len(samples) < 2 and time.monotonic() < deadline:
            QTest.qWait(25)
        assert len(samples) >= 2
        dashboard = window.dashboard
        assert dashboard.histories["cpu"].samples
        assert dashboard.histories["memory"].samples
        assert window.processes.model.rowCount() > 0
        assert "Operating system" in window.system.details.text()
        assert dashboard.hero.text() == "Your system, in real time."

        window.collapse_button.click()
        QTest.qWait(window.sidebar_animation.duration() + 50)
        assert window.sidebar.width() == COLLAPSED_WIDTH
        window.nav_group.button(1).click()
        assert window.pages.currentWidget() is window.processes
        window.collapse_button.click()
        QTest.qWait(window.sidebar_animation.duration() + 50)
        assert window.sidebar.width() == EXPANDED_WIDTH
        assert window.nav_group.button(1).text() == "Processes"

        window.nav_group.button(0).click()
        dashboard.chart.ranges.button(300).click()
        assert dashboard.chart.resource_plot.getPlotItem().viewRange()[0] == [-300, 0]
        dashboard.chart.views.button(1).click()
        assert dashboard.chart.plot_pages.currentWidget() is dashboard.chart.network_plot
        assert dashboard.chart.network_plot.series == NETWORK_SERIES
        assert dashboard.chart.network_plot.getPlotItem().viewRange()[0] == [-300, 0]

        window.glass_action.setChecked(False)
        assert not window.background.glass
        assert all(not panel.glass for panel in window.findChildren(GlassPanel))
        assert settings.value("appearance/glass", type=bool) is False
        window.motion_action.setChecked(True)
        assert settings.value("appearance/reducedMotion", type=bool) is True
        window.resize(650, 515)
        app.processEvents()
        assert window.sidebar.width() == COLLAPSED_WIDTH
        assert dashboard.layout_mode == (True, True)
        assert window.dashboard_scroll.verticalScrollBar().maximum() > 0
    finally:
        window.close()
        assert window.worker.wait(8000)
        app.processEvents()
    assert not window.isVisible()



def test_history_windows_keep_real_timestamps_and_missing_samples():
    history = History()
    for timestamp, value in ((0, 3), (100, 10), (280, None), (310, 25)):
        history.append(timestamp, value)
    assert history.recent(310, 60) == [(-30, None), (0, 25)]
    assert history.recent(310, 300) == [(-210, 10), (-30, None), (0, 25)]
    assert len(history.samples) == 3


def test_chart_hover_returns_actual_readings_without_interpolation(app):
    from ui.charts import PerformancePlot
    from ui.dashboard import RESOURCE_SERIES

    histories = {key: History() for key, _, _ in RESOURCE_SERIES}
    histories["cpu"].append(42, 20)
    histories["memory"].append(42, None)
    histories["cpu"].append(44, 90)
    histories["memory"].append(44, 50)
    plot = PerformancePlot(RESOURCE_SERIES, percent=True)
    plot.refresh(histories, 44, 60)
    assert plot.readings_at(-10) is None
    assert plot.readings_at(-1.8) == (-2, [("CPU", 20), ("Memory", None)])
    assert plot.readings_at(-.2) == (0, [("CPU", 90), ("Memory", 50)])
    plot.close()
