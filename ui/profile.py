"""Preferences live alongside the existing per-user credential database."""
from pathlib import Path

from PySide6.QtCore import QSettings


def open_preferences(profile_dir: Path, legacy=None) -> QSettings:
    path = profile_dir / "preferences.ini"
    settings = QSettings(str(path), QSettings.Format.IniFormat)
    settings.setFallbacksEnabled(False)
    if not path.exists():
        if legacy is None:
            legacy = QSettings("SystemPulse", "SystemPulse")
        for key in legacy.allKeys():
            settings.setValue(key, legacy.value(key))
        settings.sync()
    return settings
