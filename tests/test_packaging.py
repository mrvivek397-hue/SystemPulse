from PySide6.QtCore import QSettings

from ui.packaging_check import run_check
from ui.profile import open_preferences


def test_installed_assets_and_qt_chart_can_load(qt_app, tmp_path):
    report = tmp_path / "check.txt"
    assert run_check(qt_app, report) == 0
    assert report.read_text(encoding="utf-8").strip() == "SystemPulse packaging check passed."
    assert list(tmp_path.iterdir()) == [report]


def test_preferences_migrate_once_and_keep_existing_profile_data(tmp_path):
    legacy = QSettings(str(tmp_path / "legacy.ini"), QSettings.Format.IniFormat)
    legacy.setValue("appearance/glass", False)
    legacy.sync()
    profile = tmp_path / "profile"
    profile.mkdir()
    credentials = profile / "credentials.sqlite3"
    credentials.write_bytes(b"fixture")
    prefs = open_preferences(profile, legacy)
    assert prefs.value("appearance/glass", type=bool) is False
    prefs.setValue("monitoring/units", "binary")
    prefs.sync()
    legacy.setValue("appearance/glass", True)
    legacy.sync()
    reopened = open_preferences(profile, legacy)
    assert reopened.value("appearance/glass", type=bool) is False
    assert reopened.value("monitoring/units") == "binary"
    assert credentials.read_bytes() == b"fixture"
