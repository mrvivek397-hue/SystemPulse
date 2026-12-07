from PySide6.QtWidgets import QDialog

from core.auth import LocalCredentials
from ui.sign_in import SignInDialog

PASSPHRASE = "Oak trees grow slowly"


def test_credentials_persist_and_refuse_overwrite(tmp_path):
    path = tmp_path / "profile" / "credentials.sqlite3"
    credentials = LocalCredentials(path)
    assert not credentials.is_configured()
    assert not credentials.verify(PASSPHRASE)
    assert credentials.create(PASSPHRASE)
    reopened = LocalCredentials(path)
    assert reopened.is_configured()
    assert not reopened.create("Another local passphrase")
    assert not reopened.verify("Another local passphrase")
    assert reopened.verify(PASSPHRASE)
    assert PASSPHRASE.encode() not in path.read_bytes()


def test_dialog_requires_matching_setup_and_correct_sign_in(tmp_path, qt_app):
    credentials = LocalCredentials(tmp_path / "credentials.sqlite3")
    setup = SignInDialog(credentials)
    setup.password.setText(PASSPHRASE)
    setup.confirm.setText("Different passphrase")
    setup.submit.click()
    assert not credentials.is_configured()
    setup.password.setText(PASSPHRASE)
    setup.confirm.setText(PASSPHRASE)
    setup.submit.click()
    assert setup.result() == QDialog.DialogCode.Accepted

    sign_in = SignInDialog(credentials)
    sign_in.password.setText("Wrong local passphrase")
    sign_in.submit.click()
    assert sign_in.result() != QDialog.DialogCode.Accepted
    assert not sign_in.submit.isEnabled()
    sign_in.retry_timer.stop()
    sign_in.allow_retry()
    sign_in.password.setText(PASSPHRASE)
    sign_in.submit.click()
    assert sign_in.result() == QDialog.DialogCode.Accepted
