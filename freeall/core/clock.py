"""The user's clock. Day boundaries ("today", "done today") follow the user's timezone, not the machine's.

Set it with `freeall init --timezone Asia/Tokyo`, `timezone:` in config.yaml, or FREEALL_TZ. When none is set,
the machine's local zone is used. This matters when FreeAll runs on a server or in an agent sandbox (often UTC).
"""

from __future__ import annotations

import datetime as dt
import os
from functools import lru_cache
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

import yaml

from .. import paths


@lru_cache(maxsize=8)
def _config_tz(path: str, mtime: float) -> str | None:
    try:
        with open(path, encoding="utf-8") as fh:
            data = yaml.safe_load(fh) or {}
    except (OSError, yaml.YAMLError):
        return None
    return data.get("timezone") if isinstance(data, dict) else None


def tz_name() -> str | None:
    name = os.environ.get("FREEALL_TZ")
    if name:
        return name
    p = paths.home() / "config.yaml"
    if p.exists():
        return _config_tz(str(p), p.stat().st_mtime)
    return None


def validate_tz(name: str) -> str:
    try:
        ZoneInfo(name)
    except (ZoneInfoNotFoundError, ValueError) as e:
        raise ValueError(f"unknown timezone '{name}' (use an IANA name such as Asia/Shanghai)") from e
    return name


def tz() -> dt.tzinfo | None:
    name = tz_name()
    if not name:
        return None
    try:
        return ZoneInfo(name)
    except (ZoneInfoNotFoundError, ValueError):
        return None


def now() -> dt.datetime:
    z = tz()
    return dt.datetime.now(z) if z else dt.datetime.now(dt.UTC).astimezone()


def today() -> dt.date:
    return now().date()


def to_local(value: str | dt.datetime) -> dt.datetime:
    """Parse an ISO timestamp and express it on the user's clock (naive values are taken as already local)."""
    d = dt.datetime.fromisoformat(value) if isinstance(value, str) else value
    if d.tzinfo is None:
        z = tz()
        return d.replace(tzinfo=z) if z else d.astimezone()
    z = tz()
    return d.astimezone(z) if z else d.astimezone()
