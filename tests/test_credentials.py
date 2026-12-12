import pytest

from freeall.core.credentials import CredentialError, CredentialStore, _FileBackend


def test_file_backend_roundtrip_is_encrypted(freeall_home):
    store = CredentialStore()
    assert store.backend.name == "encrypted-file"
    store.set("openrouter-free", "api_key", "sk-test-value")
    assert store.get("openrouter-free", "api_key") == "sk-test-value"
    raw = (freeall_home / "credentials.enc").read_bytes()
    assert b"sk-test-value" not in raw
    store.delete("openrouter-free", "api_key")
    assert store.get("openrouter-free", "api_key") is None


def test_wrong_passphrase_fails(freeall_home):
    CredentialStore().set("x", "k", "v")
    with pytest.raises(CredentialError):
        CredentialStore(_FileBackend(passphrase="nope")).get("x", "k")


def test_refuses_card_and_id_data():
    with pytest.raises(CredentialError):
        CredentialStore().set("bank", "card_number", "4111")
    with pytest.raises(CredentialError):
        CredentialStore().set("gov", "passport", "X")


def test_no_passphrase_no_keyring(monkeypatch):
    monkeypatch.delenv("FREEALL_PASSPHRASE")
    with pytest.raises(CredentialError):
        CredentialStore()
