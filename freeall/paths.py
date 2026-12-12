"""Locate bundled data (catalog, SOPs, templates) and the user's local state directory."""

from __future__ import annotations

import contextlib
import os
from pathlib import Path

_PKG = Path(__file__).resolve().parent
_REPO = _PKG.parent


def _data_dir(name: str, repo_rel: str) -> Path:
    env = os.environ.get(f"FREEALL_{name.upper()}_DIR")
    if env:
        return Path(env)
    bundled = _PKG / "_data" / name
    if bundled.is_dir():
        return bundled
    return _REPO / repo_rel


def catalog_dir() -> Path:
    return _data_dir("catalog", "catalog")


def sop_dir() -> Path:
    return _data_dir("sop", "sop")


def templates_dir() -> Path:
    return _data_dir("templates", "report/templates")


def home() -> Path:
    """User state lives here and never leaves the machine. Override with FREEALL_HOME."""
    p = Path(os.environ.get("FREEALL_HOME") or Path.home() / ".freeall")
    p.mkdir(parents=True, exist_ok=True)
    with contextlib.suppress(OSError):
        p.chmod(0o700)
    return p
