"""Controls for the persistent local appearance and sampling preferences."""
from PySide6.QtWidgets import QCheckBox, QComboBox, QFormLayout

from ui.theme import GlassPanel

FONT_SIZES = (13, 14, 16, 18)
REFRESH_SECONDS = (0.5, 1.0, 2.0, 5.0)


def choice(current, options):
    control = QComboBox()
    for label, value in options:
        control.addItem(label, value)
    control.setCurrentIndex(control.findData(current))
    return control


class SettingsPage(GlassPanel):
    def __init__(self, light, font_size, units, interval, glass, animations):
        super().__init__()
        form = QFormLayout(self)
        form.setContentsMargins(20, 20, 20, 20)
        form.setSpacing(14)
        self.appearance = choice(light, (("Dark", False), ("Light", True)))
        self.font_size = choice(font_size, tuple((f"{size} px", size) for size in FONT_SIZES))
        self.units = choice(units, (("Decimal (KB, MB, GB)", "decimal"), ("Binary (KiB, MiB, GiB)", "binary")))
        self.interval = choice(interval, tuple((f"{seconds:g} s", seconds) for seconds in REFRESH_SECONDS))
        self.glass_control = QCheckBox("Show glass and ambient lighting")
        self.glass_control.setChecked(glass)
        self.animation_control = QCheckBox("Play window transitions")
        self.animation_control.setChecked(animations)
        for label, control in (
            ("Appearance", self.appearance), ("Text size", self.font_size), ("Byte units", self.units),
            ("Refresh interval", self.interval), ("Glass effects", self.glass_control),
            ("Animations", self.animation_control),
        ):
            control.setAccessibleName(label)
            form.addRow(label, control)
