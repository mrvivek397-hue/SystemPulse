import time

import pytest
from PySide6.QtCore import QSettings, Qt
from PySide6.QtTest import QTest

from core.metrics import Process
from ui.charts import History
from ui.dashboard import NETWORK_SERIES
from ui.processes import ProcessesPage
from ui.theme import GlassPanel, apply_theme
from ui.window import COLLAPSED_WIDTH, EXPANDED_WIDTH, MainWindow


@pytest.fixture(scope="module")
def app(qt_app):
    apply_theme(qt_app)
    return qt_app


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
        assert dashboard.hero.accessibleName() == "Your system, in real time."

        window.collapse_button.click()
        QTest.qWait(window.sidebar_animation.duration() + 50)
        assert window.sidebar.width() == COLLAPSED_WIDTH
        window.nav_group.button(5).click()
        assert window.pages.currentWidget() is window.processes
        window.collapse_button.click()
        QTest.qWait(window.sidebar_animation.duration() + 50)
        assert window.sidebar.width() == EXPANDED_WIDTH
        assert window.nav_group.button(5).text() == "Processes"

        window.nav_group.button(0).click()
        dashboard.chart.ranges.button(300).click()
        assert dashboard.chart.resource_plot.getPlotItem().viewRange()[0] == [-300, 0]
        dashboard.chart.views.button(1).click()
        assert dashboard.chart.plot_pages.currentWidget() is dashboard.chart.network_plot
        assert dashboard.chart.network_plot.series == NETWORK_SERIES
        assert dashboard.chart.network_plot.getPlotItem().viewRange()[0] == [-300, 0]

        window.settings_page.glass_control.setChecked(False)
        assert not window.background.glass
        assert all(not panel.glass for panel in window.findChildren(GlassPanel))
        assert settings.value("appearance/glass", type=bool) is False
        window.settings_page.animation_control.setChecked(False)
        assert settings.value("appearance/reducedMotion", type=bool) is True
        window.nav_group.button(7).click()
        assert window.pages.currentWidget() is window.settings_page
        window.appearance_button.click()
        assert window.light and settings.value("appearance/light", type=bool)
        controls = window.settings_page
        controls.units.setCurrentIndex(controls.units.findData("binary"))
        assert window.processes.model.units == "binary"
        assert window.dashboard.chart.network_plot.units == "binary"
        assert window.dashboard.chart.network_plot.getPlotItem().getAxis("left").tickStrings([1024], 1, 1) == ["1.0 KiB/s"]
        controls.font_size.setCurrentIndex(controls.font_size.findData(18))
        assert settings.value("appearance/fontSize", type=int) == 18
        controls.interval.setCurrentIndex(controls.interval.findData(0.5))
        assert window.worker.interval == 0.5
        assert settings.value("monitoring/interval", type=float) == 0.5
        window.nav_group.button(0).click()
        window.resize(650, 515)
        app.processEvents()
        assert window.sidebar.width() == COLLAPSED_WIDTH
        assert dashboard.layout_mode == (True, True)
        assert window.dashboard_scroll.verticalScrollBar().maximum() > 0
        for index, page in ((1, window.processor), (2, window.memory), (3, window.storage),
                            (4, window.network), (5, window.processes), (6, window.system)):
            window.nav_group.button(index).click()
            assert window.pages.currentWidget() is page
        assert "Download" in window.network.reading.text()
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



def test_largest_font_near_compact_breakpoint_has_room_for_brand_and_chart_buttons(app, tmp_path):
    settings = QSettings(str(tmp_path / "large-text.ini"), QSettings.Format.IniFormat)
    settings.setValue("appearance/fontSize", 18)
    settings.setValue("appearance/reducedMotion", True)
    window = MainWindow(settings)
    window.resize(770, 530)
    window.show()
    try:
        QTest.qWait(100)
        assert window.brand.width() >= window.brand.minimumSizeHint().width()
        chart = window.dashboard.chart
        for button in chart.views.buttons() + chart.ranges.buttons():
            assert button.width() >= button.minimumSizeHint().width()
    finally:
        window.close()
        assert window.worker.wait(8000)
        app.processEvents()
