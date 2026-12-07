"""Main window, navigation and appearance preferences."""
from PySide6.QtCore import QEasingCurve, QPropertyAnimation, QSettings, QSize, Qt, QVariantAnimation
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import (
    QApplication, QBoxLayout, QButtonGroup, QGraphicsOpacityEffect, QHBoxLayout, QMainWindow,
    QPushButton, QScrollArea, QStackedWidget, QVBoxLayout, QWidget,
)

from ui.dashboard import Dashboard, NETWORK_SERIES, RESOURCE_SERIES, label
from ui.formatting import rate
from ui.pages import MetricPage, StoragePage, SystemPage
from ui.processes import ProcessesPage
from ui.settings import FONT_SIZES, REFRESH_SECONDS, SettingsPage
from ui.theme import ASSETS, NAVY, GlassBackground, GlassPanel, apply_theme, icon
from ui.worker import MonitoringThread

EXPANDED_WIDTH = 230
COLLAPSED_WIDTH = 66


class MainWindow(QMainWindow):
    def __init__(self, settings=None):
        super().__init__()
        self.setWindowTitle("SystemPulse")
        self.setMinimumSize(650, 515)
        self.resize(1310, 800)
        self.closing = False
        self.preferences = settings if settings is not None else QSettings("SystemPulse", "SystemPulse")
        self.glass_enabled = self.preferences.value("appearance/glass", True, type=bool)
        self.reduced_motion = self.preferences.value("appearance/reducedMotion", False, type=bool)
        self.light = self.preferences.value("appearance/light", False, type=bool)
        self.font_size = self.preferences.value("appearance/fontSize", 14, type=int)
        if self.font_size not in FONT_SIZES:
            self.font_size = 14
        self.units = self.preferences.value("monitoring/units", "decimal")
        if self.units not in ("decimal", "binary"):
            self.units = "decimal"
        self.interval = self.preferences.value("monitoring/interval", 1.0, type=float)
        if self.interval not in REFRESH_SECONDS:
            self.interval = 1.0
        apply_theme(QApplication.instance(), self.light, self.font_size)
        self.collapsed = False
        self.preferred_collapsed = False
        self.narrow = False
        self.background = GlassBackground()
        self.setCentralWidget(self.background)
        shell = QHBoxLayout(self.background)
        shell.setContentsMargins(0, 0, 0, 0)
        shell.setSpacing(0)

        self.sidebar = GlassPanel(rail=True)
        self.sidebar.setObjectName("sidebar")
        self.sidebar.setFixedWidth(EXPANDED_WIDTH)
        navigation = QVBoxLayout(self.sidebar)
        navigation.setContentsMargins(14, 20, 14, 18)
        navigation.setSpacing(7)
        self.brand_row = QHBoxLayout()
        self.brand_row.setSpacing(6)
        self.logo = label()
        self.logo.setPixmap(QIcon(str(ASSETS / "waveform.svg")).pixmap(QSize(34, 34), self.devicePixelRatioF()))
        self.logo.setFixedSize(34, 34)
        self.logo.setAccessibleName("SystemPulse")
        self.brand = label("SystemPulse", name="brand")
        self.brand_row.addWidget(self.logo, 0, Qt.AlignmentFlag.AlignHCenter)
        self.brand_row.addWidget(self.brand, 1)
        self.collapse_button = QPushButton()
        self.collapse_button.setObjectName("collapseSidebar")
        self.collapse_button.setFixedWidth(30)
        self.collapse_button.setIcon(icon("panel-left-close", NAVY))
        self.collapse_button.setIconSize(QSize(17, 17))
        self.collapse_button.setAccessibleName("Collapse sidebar")
        self.collapse_button.setToolTip("Collapse sidebar")
        self.collapse_button.setStyleSheet("padding: 2px;")
        self.brand_row.addWidget(self.collapse_button, 0, Qt.AlignmentFlag.AlignHCenter)
        navigation.addLayout(self.brand_row)
        navigation.addSpacing(17)

        self.content = QWidget()
        content_layout = QVBoxLayout(self.content)
        content_layout.setContentsMargins(21, 12, 19, 18)
        content_layout.setSpacing(10)
        header = QHBoxLayout()
        self.heading = label("Overview", name="pageTitle")
        header.addWidget(self.heading)
        header.addStretch()
        self.appearance_button = QPushButton()
        self.appearance_button.setFixedSize(35, 35)
        self.appearance_button.setObjectName("appearanceToggle")
        self.appearance_button.clicked.connect(self.toggle_theme)
        header.addWidget(self.appearance_button)
        content_layout.addLayout(header)
        self.pages = QStackedWidget()
        content_layout.addWidget(self.pages, 1)
        shell.addWidget(self.sidebar)
        shell.addWidget(self.content, 1)

        self.dashboard = Dashboard()
        self.dashboard_scroll = QScrollArea()
        self.dashboard_scroll.setWidgetResizable(True)
        self.dashboard_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.dashboard_scroll.viewport().setObjectName("scrollViewport")
        self.dashboard_scroll.setWidget(self.dashboard)
        self.dashboard.setAutoFillBackground(False)
        self.dashboard_scroll.viewport().setAutoFillBackground(False)
        self.processes = ProcessesPage()
        self.storage = StoragePage()
        self.system = SystemPage()
        self.processor = MetricPage(RESOURCE_SERIES[:1], percent=True)
        self.memory = MetricPage(RESOURCE_SERIES[1:], percent=True)
        self.network = MetricPage(NETWORK_SERIES, percent=False)
        self.settings_page = SettingsPage(self.light, self.font_size, self.units, self.interval,
                                          self.glass_enabled, not self.reduced_motion)
        self.sections = (
            ("Overview", "house", self.dashboard_scroll),
            ("Processor", "cpu", self.processor),
            ("Memory", "memory-stick", self.memory),
            ("Storage", "hard-drive", self.storage),
            ("Network", "wifi", self.network),
            ("Processes", "list-tree", self.processes),
            ("System", "monitor", self.system),
            ("Settings", "settings", self.settings_page),
        )
        self.nav_group = QButtonGroup(self)
        for index, (name, glyph, page) in enumerate(self.sections):
            button = self.navigation_button(name, glyph)
            button.setCheckable(True)
            button.setChecked(index == 0)
            navigation.addWidget(button)
            self.nav_group.addButton(button, index)
            self.pages.addWidget(page)
        self.nav_group.idClicked.connect(self.change_page)
        navigation.addStretch()

        self.live = label("Waiting for readings", name="monitorStatus", small=True)
        self.live.setWordWrap(True)
        self.live.setTextFormat(Qt.TextFormat.RichText)
        self.monitor_status("Waiting for readings")
        navigation.addWidget(self.live)
        self.settings_page.glass_control.toggled.connect(self.set_glass)
        self.settings_page.animation_control.toggled.connect(lambda enabled: self.set_reduced_motion(not enabled))
        self.settings_page.appearance.currentIndexChanged.connect(
            lambda: self.set_theme(self.settings_page.appearance.currentData()))
        self.settings_page.font_size.currentIndexChanged.connect(
            lambda: self.set_font_size(self.settings_page.font_size.currentData()))
        self.settings_page.units.currentIndexChanged.connect(
            lambda: self.set_units(self.settings_page.units.currentData()))
        self.settings_page.interval.currentIndexChanged.connect(
            lambda: self.set_interval(self.settings_page.interval.currentData()))

        self.sidebar_animation = QVariantAnimation(self)
        self.sidebar_animation.setDuration(175)
        self.sidebar_animation.setEasingCurve(QEasingCurve.Type.InOutCubic)
        self.sidebar_animation.valueChanged.connect(self.sidebar.setFixedWidth)
        self.sidebar_animation.finished.connect(self.apply_sidebar_labels)
        self.collapse_button.clicked.connect(self.toggle_sidebar)
        self.transition = QPropertyAnimation(self)
        self.transition.setDuration(175)
        self.transition.setEasingCurve(QEasingCurve.Type.OutCubic)
        self.transition.finished.connect(self.clear_transition)
        self.transition_target = None

        self.refresh_appearance()
        self.set_units(self.units)
        self.nav_group.button(0).setFocus()
        self.change_page(0, animate=False)
        self.worker = MonitoringThread(self, interval=self.interval)
        self.worker.metrics_updated.connect(self.update_metrics)
        self.worker.inventory_updated.connect(self.update_inventory)
        self.worker.system_updated.connect(self.update_information)
        self.worker.finished.connect(self.close_after_sampling)
        self.worker.start()

    @staticmethod
    def navigation_button(name, glyph):
        button = QPushButton(name)
        button.setProperty("nav", True)
        button.setIcon(icon(glyph, NAVY))
        button.setIconSize(QSize(18, 18))
        button.setAccessibleName(name)
        button.setToolTip(name)
        return button

    def showEvent(self, event):
        super().showEvent(event)
        if not self.property("startupPlayed"):
            self.setProperty("startupPlayed", True)
            self.fade(self.content, .68)

    def change_page(self, index, animate=True):
        name, _, page = self.sections[index]
        changed = self.pages.currentWidget() is not page
        self.pages.setCurrentIndex(index)
        self.heading.setText(name)
        self.heading.setVisible(index != 0)
        for button in self.nav_group.buttons():
            active = self.nav_group.id(button) == index
            button.setChecked(active)
        self.refresh_metric_page()
        if animate and changed:
            self.fade(page, .78)

    def fade(self, target, start):
        if self.reduced_motion:
            return
        self.clear_transition()
        effect = QGraphicsOpacityEffect(target)
        effect.setOpacity(start)
        target.setGraphicsEffect(effect)
        self.transition_target = target
        self.transition.setTargetObject(effect)
        self.transition.setPropertyName(b"opacity")
        self.transition.setStartValue(start)
        self.transition.setEndValue(1.0)
        self.transition.start()

    def clear_transition(self):
        self.transition.stop()
        self.transition.setTargetObject(None)
        if self.transition_target is not None:
            self.transition_target.setGraphicsEffect(None)
            self.transition_target = None

    def resizeEvent(self, event):
        super().resizeEvent(event)
        narrow = event.size().width() < 760
        if hasattr(self, "sidebar_animation") and self.narrow != narrow:
            self.narrow = narrow
            self.set_sidebar(narrow or self.preferred_collapsed, animate=False)

    def toggle_sidebar(self):
        collapsed = not self.collapsed
        if not self.narrow:
            self.preferred_collapsed = collapsed
        self.set_sidebar(collapsed)

    def set_sidebar(self, collapsed, animate=True):
        self.collapsed = collapsed
        self.sidebar_animation.stop()
        width = COLLAPSED_WIDTH if self.collapsed else EXPANDED_WIDTH
        if self.collapsed:
            self.apply_sidebar_labels()
        if self.reduced_motion or not animate:
            self.sidebar.setFixedWidth(width)
            self.apply_sidebar_labels()
        else:
            self.sidebar_animation.setStartValue(self.sidebar.width())
            self.sidebar_animation.setEndValue(width)
            self.sidebar_animation.start()

    def apply_sidebar_labels(self):
        self.brand.setVisible(not self.collapsed)
        direction = QBoxLayout.Direction.TopToBottom if self.collapsed else QBoxLayout.Direction.LeftToRight
        self.brand_row.setDirection(direction)
        self.live.setProperty("collapsed", self.collapsed)
        self.monitor_status(self.live.accessibleName())
        for button in self.nav_group.buttons():
            button.setText("" if self.collapsed else button.accessibleName())
            button.setProperty("collapsed", self.collapsed)
            button.style().unpolish(button)
            button.style().polish(button)
        action = "Expand sidebar" if self.collapsed else "Collapse sidebar"
        self.collapse_button.setIcon(icon("panel-left" if self.collapsed else "panel-left-close", NAVY))
        self.collapse_button.setAccessibleName(action)
        self.collapse_button.setToolTip(action)

    def refresh_appearance(self):
        self.background.set_appearance(self.glass_enabled, self.light)
        for panel in self.findChildren(GlassPanel):
            panel.set_appearance(self.glass_enabled, self.light)
        glyph, action = ("moon", "Switch to dark appearance") if self.light else ("sun", "Switch to light appearance")
        self.appearance_button.setIcon(icon(glyph, NAVY))
        self.appearance_button.setToolTip(action)
        self.appearance_button.setAccessibleName(action)
        self.dashboard.reflow()
        self.dashboard.chart.reflow()
        if self.dashboard.isVisible():
            self.dashboard.refresh_plot()
        self.refresh_metric_page()

    def toggle_theme(self):
        control = self.settings_page.appearance
        control.setCurrentIndex(control.findData(not self.light))

    def set_theme(self, light):
        self.light = light
        self.preferences.setValue("appearance/light", light)
        apply_theme(QApplication.instance(), light, self.font_size)
        self.refresh_appearance()

    def set_font_size(self, size):
        self.font_size = size
        self.preferences.setValue("appearance/fontSize", size)
        apply_theme(QApplication.instance(), self.light, size)
        self.refresh_appearance()

    def set_glass(self, enabled):
        self.glass_enabled = enabled
        self.preferences.setValue("appearance/glass", enabled)
        self.refresh_appearance()

    def set_units(self, units):
        self.units = units
        self.preferences.setValue("monitoring/units", units)
        self.dashboard.set_units(units)
        self.processes.model.set_units(units)
        self.storage.set_units(units)
        self.network.plot.set_units(units)
        self.refresh_memory_capacity()
        self.refresh_metric_page()

    def set_interval(self, interval):
        self.interval = interval
        self.preferences.setValue("monitoring/interval", interval)
        self.worker.set_interval(interval)

    def set_reduced_motion(self, enabled):
        self.reduced_motion = enabled
        self.preferences.setValue("appearance/reducedMotion", enabled)
        if enabled:
            self.clear_transition()
            self.sidebar_animation.stop()
            self.sidebar.setFixedWidth(COLLAPSED_WIDTH if self.collapsed else EXPANDED_WIDTH)
            self.apply_sidebar_labels()

    def refresh_memory_capacity(self):
        sample = self.dashboard.latest_sample
        memory = sample.memory if sample is not None else None
        self.system.update_memory(memory.total if memory else None, self.units)

    def refresh_metric_page(self):
        page = self.pages.currentWidget()
        sample = self.dashboard.latest_sample
        if not isinstance(page, MetricPage) or sample is None:
            return
        if page is self.network:
            sent, received = sample.network or (None, None)
            text = f"Download {rate(received, self.units)}  ·  Upload {rate(sent, self.units)}"
        else:
            card = self.dashboard.cards["cpu" if page is self.processor else "memory"]
            text = f"{card.value.accessibleName()}  ·  {card.detail.text()}"
        page.reading.setText(text)
        page.plot.refresh(self.dashboard.histories, sample.timestamp, self.dashboard.chart.seconds)

    def update_metrics(self, sample):
        self.dashboard.update_metrics(sample)
        self.refresh_memory_capacity()
        self.refresh_metric_page()
        if not self.closing and self.live.accessibleName() != "Monitoring active":
            self.monitor_status("Monitoring active")

    def update_inventory(self, disks, processes):
        self.storage.update_disks(disks)
        self.dashboard.update_disks(disks)
        self.processes.update_processes(processes)

    def update_information(self, information):
        self.system.update_information(information)
        self.dashboard.summary.set_information(information)

    def monitor_status(self, status):
        self.live.setAccessibleName(status)
        self.live.setToolTip(status)
        self.live.setAlignment(Qt.AlignmentFlag.AlignCenter if self.collapsed else Qt.AlignmentFlag.AlignVCenter)
        color = "#A65336" if status == "Monitoring active" else "#68564D"
        dot = f'<span style="color:{color}">●</span>'
        self.live.setText(dot if self.collapsed else f"{dot} &nbsp; {status}")
        self.live.style().unpolish(self.live)
        self.live.style().polish(self.live)

    def close_after_sampling(self):
        if self.closing:
            self.close()

    def closeEvent(self, event):
        if self.worker.isRunning():
            self.closing = True
            self.worker.stop()
            self.monitor_status("Closing…")
            event.ignore()
        else:
            super().closeEvent(event)
