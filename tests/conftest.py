import pytest


@pytest.fixture(autouse=True)
def freeall_home(tmp_path, monkeypatch):
    """Every test gets its own ~/.freeall; never touch the real one."""
    home = tmp_path / "home"
    monkeypatch.setenv("FREEALL_HOME", str(home))
    monkeypatch.setenv("FREEALL_NO_KEYRING", "1")
    monkeypatch.setenv("FREEALL_PASSPHRASE", "test-passphrase")
    return home
