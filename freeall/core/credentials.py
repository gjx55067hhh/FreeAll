"""Local credential store. Secrets never leave this machine.

Primary backend: the OS keyring (macOS Keychain, Windows Credential Manager, Secret Service).
Fallback (headless Linux, CI): a Fernet-encrypted file in ~/.freeall, keyed by scrypt(FREEALL_PASSPHRASE).
FreeAll stores only what the user chooses to store (e.g. an API key used to read a balance).
It never stores card numbers, ID documents or phone verification codes.
"""

from __future__ import annotations

import base64
import contextlib
import json
import os
from pathlib import Path

from .. import paths

SERVICE = "freeall"
FORBIDDEN_KEYS = {"card", "card_number", "cvv", "cvc", "ssn", "id_number", "passport"}


class CredentialError(Exception):
    pass


def _keyring_usable() -> bool:
    if os.environ.get("FREEALL_NO_KEYRING"):
        return False
    try:
        import keyring
        from keyring.backends import fail

        kr = keyring.get_keyring()
        if isinstance(kr, fail.Keyring):
            return False
        return getattr(kr, "priority", 1) > 0
    except Exception:
        return False


class _KeyringBackend:
    name = "keyring"

    def get(self, ref: str) -> str | None:
        import keyring

        return keyring.get_password(SERVICE, ref)

    def set(self, ref: str, value: str) -> None:
        import keyring

        keyring.set_password(SERVICE, ref, value)

    def delete(self, ref: str) -> None:
        import keyring

        with contextlib.suppress(keyring.errors.PasswordDeleteError):
            keyring.delete_password(SERVICE, ref)


class _FileBackend:
    name = "encrypted-file"

    def __init__(self, file: Path | None = None, passphrase: str | None = None):
        self.file = file or paths.home() / "credentials.enc"
        self.salt_file = self.file.with_suffix(".salt")
        pw = passphrase if passphrase is not None else os.environ.get("FREEALL_PASSPHRASE")
        if not pw:
            raise CredentialError("No OS keyring available. Set FREEALL_PASSPHRASE to use the encrypted file store.")
        self._fernet = self._make_fernet(pw)

    def _make_fernet(self, pw: str):
        from cryptography.fernet import Fernet
        from cryptography.hazmat.primitives.kdf.scrypt import Scrypt

        if self.salt_file.exists():
            salt = self.salt_file.read_bytes()
        else:
            salt = os.urandom(16)
            self.salt_file.write_bytes(salt)
            _chmod(self.salt_file)
        key = Scrypt(salt=salt, length=32, n=2**15, r=8, p=1).derive(pw.encode())
        return Fernet(base64.urlsafe_b64encode(key))

    def _read(self) -> dict[str, str]:
        if not self.file.exists():
            return {}
        from cryptography.fernet import InvalidToken

        try:
            return json.loads(self._fernet.decrypt(self.file.read_bytes()))
        except InvalidToken as e:
            raise CredentialError("Wrong FREEALL_PASSPHRASE for the credential file") from e

    def _write(self, data: dict[str, str]) -> None:
        self.file.write_bytes(self._fernet.encrypt(json.dumps(data).encode()))
        _chmod(self.file)

    def get(self, ref: str) -> str | None:
        return self._read().get(ref)

    def set(self, ref: str, value: str) -> None:
        d = self._read()
        d[ref] = value
        self._write(d)

    def delete(self, ref: str) -> None:
        d = self._read()
        d.pop(ref, None)
        self._write(d)


def _chmod(p: Path) -> None:
    with contextlib.suppress(OSError):
        p.chmod(0o600)


class CredentialStore:
    def __init__(self, backend=None):
        self.backend = backend or (_KeyringBackend() if _keyring_usable() else _FileBackend())

    @staticmethod
    def _ref(channel: str, key: str) -> str:
        if key.lower() in FORBIDDEN_KEYS:
            raise CredentialError(f"FreeAll refuses to store '{key}': card and ID data stay with the human.")
        return f"{channel}:{key}"

    def get(self, channel: str, key: str) -> str | None:
        return self.backend.get(self._ref(channel, key))

    def set(self, channel: str, key: str, value: str) -> None:
        self.backend.set(self._ref(channel, key), value)

    def delete(self, channel: str, key: str) -> None:
        self.backend.delete(self._ref(channel, key))
