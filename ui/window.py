"""Main window, navigation and appearance preferences."""
from PySide6.QtCore import QEasingCurve, QPropertyAnimation, QSettings, QSize, Qt, QVariantAnimation
from PySide6.QtGui import QIcon, QAction
from PySide6.QtWidgets import (
    QBoxLayout, QButtonGroup, QGraphicsOpacityEffect, QHBoxLayout, QMainWindow, QMenu,
    QPushButton, QScrollArea, QStackedWidget, QVBoxLayout, QWidget,
)

from ui.dashboard import Dashboard, label
from ui.pages import StoragePage, SystemPage
from ui.processes import ProcessesPage
from ui.theme import ASSETS, PEACH, GlassBackground, GlassPanel, icon
from ui.worker import MonitoringThread

EXPANDED_WIDTH = 202
COLLAPSED_WIDTH = 66


class MainWindow(QMainWindow):
    def __init__(self, settings=None):
        super().__init__()
        self.setWindowTitle("SystemPulse")
        self.setMinimumSize(650, 515)
        self.resize(1280, 800)
        self.closing = False
        self.preferences = settings if settings is not None else QSettings("SystemPulse", "SystemPulse")
        self.glass_enabled = self.preferences.value("appearance/glass", True, type=bool)
        self.reduced_motion = self.preferences.value("appearance/reducedMotion", False, type=bool)
        self.collapsed = False
        self.preferred_collapsed = False
        self.narrow = False
        self.background = GlassBackground()
        self.setCentralWidget(self.background)
        shell = QHBoxLayout(self.background)
        shell.setContentsMargins(16, 16, 16, 16)
        shell.setSpacing(17)

        self.sidebar = GlassPanel(rail=True)
        self.sidebar.setObjectName("sidebar")
        self.sidebar.setFixedWidth(EXPANDED_WIDTH)
        navigation = QVBoxLayout(self.sidebar)
        navigation.setContentsMargins(10, 13, 10, 12)
        navigation.setSpacing(7)
        self.brand_row = QHBoxLayout()
        self.brand_row.setSpacing(7)
        self.logo = label()
        self.logo.setPixmap(QIcon(str(ASSETS / "systempulse.svg")).pixmap(QSize(34, 34), self.devicePixelRatioF()))
        self.logo.setFixedSize(34, 34)
        self.logo.setAccessibleName("SystemPulse")
        self.brand = label("SystemPulse", name="brand")
        self.brand_row.addWidget(self.logo, 0, Qt.AlignmentFlag.AlignHCenter)
        self.brand_row.addWidget(self.brand, 1)
        self.collapse_button = QPushButton()
        self.collapse_button.setObjectName("collapseSidebar")
        self.collapse_button.setFixedWidth(30)
        self.collapse_button.setIcon(icon("panel-left-close"))
        self.collapse_button.setIconSize(QSize(17, 17))
        self.collapse_button.setAccessibleName("Collapse sidebar")
        self.collapse_button.setToolTip("Collapse sidebar")
        self.collapse_button.setStyleSheet("padding: 2px;")
        self.brand_row.addWidget(self.collapse_button, 0, Qt.AlignmentFlag.AlignHCenter)
        navigation.addLayout(self.brand_row)
        navigation.addSpacing(17)

        self.content = QWidget()
        content_layout = QVBoxLayout(self.content)
        content_layout.setContentsMargins(1, 5, 0, 0)
        content_layout.setSpacing(10)
        header = QHBoxLayout()
        self.heading = label("Dashboard", name="pageTitle")
        header.addWidget(self.heading)
        header.addStretch()
        self.live = label("Waiting for readings", small=True, muted=True)
        header.addWidget(self.live)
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
        self.sections = (
            ("Dashboard", "layout-dashboard", self.dashboard_scroll),
            ("Processes", "list-tree", self.processes),
            ("Storage", "hard-drive", self.storage),
            ("System", "monitor", self.system),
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

        self.settings_button = self.navigation_button("Appearance", "settings")
        navigation.addWidget(self.settings_button)
        menu = QMenu(self.settings_button)
        self.glass_action = QAction("Glass effects", self, checkable=True, checked=self.glass_enabled)
        self.motion_action = QAction("Reduce motion", self, checkable=True, checked=self.reduced_motion)
        menu.addActions([self.glass_action, self.motion_action])
        self.settings_button.clicked.connect(lambda: menu.popup(
            self.settings_button.mapToGlobal(self.settings_button.rect().bottomLeft())))
        self.glass_action.toggled.connect(self.set_glass)
        self.motion_action.toggled.connect(self.set_reduced_motion)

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

        self.set_glass(self.glass_enabled)
        self.nav_group.button(0).setFocus()
        self.change_page(0, animate=False)
        self.worker = MonitoringThread(self)
        self.worker.metrics_updated.connect(self.update_metrics)
        self.worker.inventory_updated.connect(self.update_inventory)
        self.worker.system_updated.connect(self.update_information)
        self.worker.finished.connect(self.close_after_sampling)
        self.worker.start()

    @staticmethod
    def navigation_button(name, glyph):
        button = QPushButton(name)
        button.setProperty("nav", True)
        button.setProperty("glyph", glyph)
        button.setIcon(icon(glyph))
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
            button.setIcon(icon(button.property("glyph"), PEACH) if active else icon(button.property("glyph")))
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
        for button in (*self.nav_group.buttons(), self.settings_button):
            button.setText("" if self.collapsed else button.accessibleName())
            button.setProperty("collapsed", self.collapsed)
            button.style().unpolish(button)
            button.style().polish(button)
        action = "Expand sidebar" if self.collapsed else "Collapse sidebar"
        self.collapse_button.setIcon(icon("panel-left" if self.collapsed else "panel-left-close"))
        self.collapse_button.setAccessibleName(action)
        self.collapse_button.setToolTip(action)

    def set_glass(self, enabled):
        self.glass_enabled = enabled
        self.preferences.setValue("appearance/glass", enabled)
        self.background.set_glass(enabled)
        for panel in self.findChildren(GlassPanel):
            panel.set_glass(enabled)

    def set_reduced_motion(self, enabled):
        self.reduced_motion = enabled
        self.preferences.setValue("appearance/reducedMotion", enabled)
        if enabled:
            self.clear_transition()
            self.sidebar_animation.stop()
            self.sidebar.setFixedWidth(COLLAPSED_WIDTH if self.collapsed else EXPANDED_WIDTH)
            self.apply_sidebar_labels()

    def update_metrics(self, sample):
        self.dashboard.update_metrics(sample)
        if not self.closing:
            self.live.setText("Live system readings")

    def update_inventory(self, disks, processes):
        self.storage.update_disks(disks)
        self.dashboard.update_disks(disks)
        self.processes.update_processes(processes)

    def update_information(self, information):
        self.system.update_information(information)
        self.dashboard.summary.set_information(information)

    def close_after_sampling(self):
        if self.closing:
            self.close()

    def closeEvent(self, event):
        if self.worker.isRunning():
            self.closing = True
            self.worker.stop()
            self.live.setText("Closing…")
            event.ignore()
        else:
            super().closeEvent(event)
