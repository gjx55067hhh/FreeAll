"""Guard against committing personal data. Generic patterns only (this file must not contain real data)."""

import re
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
EMAIL = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
ALLOWED_EMAIL_DOMAINS = ("example.com", "example.org", "users.noreply.github.com")
PRIVATE_IP = re.compile(
    r"\b(10\.\d{1,3}\.\d{1,3}\.\d{1,3}|192\.168\.\d{1,3}\.\d{1,3}|172\.(1[6-9]|2\d|3[01])\.\d{1,3}\.\d{1,3})\b"
)
SECRET = re.compile(
    r"\b(sk-[A-Za-z0-9]{20,}|sk-or-v1-[a-f0-9]{20,}|ghp_[A-Za-z0-9]{30,}|AKIA[0-9A-Z]{16}|AIza[0-9A-Za-z_-]{30,})\b"
)
UUID = re.compile(r"\b[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}\b")
PHONE = re.compile(r"\+\d{1,3}[ -]?\d{3,4}[ -]?\d{3,4}[ -]?\d{3,4}\b")


def _files():
    try:
        out = subprocess.run(["git", "ls-files"], cwd=ROOT, capture_output=True, text=True, check=True).stdout.split()
        files = [ROOT / f for f in out]
    except Exception:
        files = [p for p in ROOT.rglob("*") if p.is_file() and ".git" not in p.parts]
    return [
        f
        for f in files
        if f.suffix in {".py", ".md", ".yaml", ".yml", ".json", ".toml", ".j2", ".html", ".svg", ".txt"}
        and f.name != "test_privacy.py"
    ]


def test_no_personal_data_patterns():
    hits = []
    for f in _files():
        text = f.read_text(encoding="utf-8", errors="ignore")
        for m in EMAIL.finditer(text):
            if not m.group(0).lower().endswith(ALLOWED_EMAIL_DOMAINS):
                hits.append(f"{f.name}: email {m.group(0)}")
        for rx, label in ((PRIVATE_IP, "private ip"), (SECRET, "secret"), (UUID, "uuid"), (PHONE, "phone")):
            for m in rx.finditer(text):
                hits.append(f"{f.name}: {label} {m.group(0)}")
    assert not hits, "\n".join(hits)
