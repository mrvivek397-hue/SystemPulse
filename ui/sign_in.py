"""Show the local credential prompt before starting system monitoring."""
import sqlite3

from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QDialog, QDialogButtonBox, QLabel, QLineEdit, QVBoxLayout

from core.auth import MAX_LENGTH, MIN_LENGTH

AUTH_ERRORS = (OSError, sqlite3.Error, ValueError)


class SignInDialog(QDialog):
    def __init__(self, credentials):
        super().__init__()
        self.credentials = credentials
        self.setup = not credentials.is_configured()
        self.failures = 0
        self.setWindowTitle("SystemPulse sign-in")
        self.setMinimumWidth(390)
        self.setStyleSheet("QDialog { background-color: #17263D; }")
        layout = QVBoxLayout(self)
        layout.setContentsMargins(22, 20, 22, 20)
        layout.setSpacing(12)
        self.heading = QLabel()
        self.heading.setObjectName("sectionTitle")
        layout.addWidget(self.heading)
        self.description = QLabel()
        self.description.setWordWrap(True)
        layout.addWidget(self.description)
        self.password = self._password_field("SystemPulse passphrase")
        self.confirm = self._password_field("Confirm passphrase")
        layout.addWidget(self.password)
        layout.addWidget(self.confirm)
        self.message = QLabel()
        self.message.setStyleSheet("color: #F2A68F;")
        self.message.setWordWrap(True)
        layout.addWidget(self.message)
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Cancel)
        self.submit = buttons.addButton("Sign in", QDialogButtonBox.ButtonRole.AcceptRole)
        self.submit.setDefault(True)
        buttons.accepted.connect(self.attempt)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)
        self.retry_timer = QTimer(self, singleShot=True)
        self.retry_timer.timeout.connect(self.allow_retry)
        self.update_mode()
        self.password.setFocus()

    @staticmethod
    def _password_field(label):
        field = QLineEdit()
        field.setEchoMode(QLineEdit.EchoMode.Password)
        field.setAccessibleName(label)
        field.setPlaceholderText(label)
        # A UTF-16 character can take two code units. Validate the real length at submission.
        field.setMaxLength((MAX_LENGTH + 1) * 2)
        return field

    def update_mode(self):
        self.heading.setText("Create a local passphrase" if self.setup else "Sign in to SystemPulse")
        self.description.setText(
            f"Choose a {MIN_LENGTH}–{MAX_LENGTH} character passphrase for this Windows profile."
            if self.setup else "Enter the local passphrase you created for SystemPulse."
        )
        self.confirm.setVisible(self.setup)
        self.submit.setText("Create passphrase" if self.setup else "Sign in")

    def attempt(self):
        if self.retry_timer.isActive():
            return
        password = self.password.text()
        confirmation = self.confirm.text()
        self.password.clear()
        self.confirm.clear()
        if self.setup and not MIN_LENGTH <= len(password) <= MAX_LENGTH:
            self.message.setText(f"Use {MIN_LENGTH}–{MAX_LENGTH} characters.")
            self.password.setFocus()
            return
        if self.setup and password != confirmation:
            self.message.setText("The passphrases didn’t match. Try again.")
            self.password.setFocus()
            return
        try:
            if self.setup:
                if self.credentials.create(password):
                    self.accept()
                    return
                self.setup = False
                self.update_mode()
                self.message.setText("A passphrase was set in another window. Sign in to continue.")
            elif self.credentials.verify(password):
                self.accept()
                return
            else:
                self.failures += 1
                delay = min(2 ** min(self.failures - 1, 5), 30)
                self.message.setText(f"Passphrase incorrect. Try again in {delay} seconds.")
                self.submit.setEnabled(False)
                self.retry_timer.start(delay * 1000)
        except AUTH_ERRORS:
            self.message.setText("SystemPulse couldn’t access the local sign-in file.")
        self.password.setFocus()

    def allow_retry(self):
        self.submit.setEnabled(True)
        self.message.clear()
