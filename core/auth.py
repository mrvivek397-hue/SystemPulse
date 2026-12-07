"""Single-profile, offline credentials stored as a salted password verifier."""
from contextlib import closing
from hashlib import scrypt
from hmac import compare_digest
from pathlib import Path
from secrets import token_bytes
import sqlite3

MIN_LENGTH = 12
MAX_LENGTH = 128


def derive(password: str, salt: bytes) -> bytes:
    return scrypt(password.encode("utf-8"), salt=salt, n=2**15, r=8, p=3,
                  maxmem=64 * 1024 * 1024, dklen=32)


class LocalCredentials:
    def __init__(self, path: Path):
        self.path = path
        path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        with closing(sqlite3.connect(path)) as db, db:
            db.execute("""
                CREATE TABLE IF NOT EXISTS credential (
                    id INTEGER PRIMARY KEY CHECK (id = 1),
                    salt BLOB NOT NULL CHECK (length(salt) = 16),
                    verifier BLOB NOT NULL CHECK (length(verifier) = 32)
                )
            """)

    def _record(self):
        with closing(sqlite3.connect(self.path)) as db:
            return db.execute("SELECT salt, verifier FROM credential WHERE id = 1").fetchone()

    def is_configured(self) -> bool:
        return self._record() is not None

    def create(self, password: str) -> bool:
        if not MIN_LENGTH <= len(password) <= MAX_LENGTH:
            raise ValueError(f"Passphrase must be {MIN_LENGTH}–{MAX_LENGTH} characters.")
        salt = token_bytes(16)
        verifier = derive(password, salt)
        with closing(sqlite3.connect(self.path)) as db, db:
            cursor = db.execute(
                "INSERT INTO credential VALUES (1, ?, ?) ON CONFLICT(id) DO NOTHING",
                (salt, verifier),
            )
            return cursor.rowcount == 1

    def verify(self, password: str) -> bool:
        if not MIN_LENGTH <= len(password) <= MAX_LENGTH:
            return False
        record = self._record()
        if record is None:
            return False
        salt, verifier = record
        return compare_digest(derive(password, salt), verifier)
