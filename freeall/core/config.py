"""Local user config at ~/.freeall/config.yaml. Never synced anywhere."""

from __future__ import annotations

import contextlib
import copy
import re
import secrets
from pathlib import Path
from typing import Any

import yaml

from .. import paths

DEFAULT_TIME = "09:10"
TIME_RE = re.compile(r"^([01]\d|2[0-3]):[0-5]\d$")

DEFAULTS: dict[str, Any] = {
    "version": 1,
    "timezone": None,  # IANA name, e.g. "Asia/Shanghai"; decides when your day starts (default: machine zone)
    "profile": {
        "emails": [],  # used only to pre-fill sign-up forms on this machine
        "region": None,  # ISO country code, e.g. "US", "CN", "JP"
        "accept": ["email", "github", "google"],  # requirement kinds this user is willing to provide
        "min_tier": "B",
    },
    "schedule": {
        "time": DEFAULT_TIME,  # daily check-in time, local clock
        "catch_up": True,  # hourly catch-up run for cooldown channels and retries
        "max_attempts": 3,  # failed check-ins are retried at most this many times a day
        "installed": None,  # cron | launchd | schtasks | agent
    },
    "agent": {
        "name": None,  # claude-code | codex | cursor | gemini-cli | mcp | other
        "browser": None,  # playwright (FreeAll drives a local browser) | agent (the agent uses its own browser)
    },
    "channels": {},  # id -> {enabled: bool, time: "HH:MM", cooldown_hours: n}
    "retry": {"attempts": 3, "base_seconds": 2.0, "max_seconds": 30.0},
    "browser": {"headless": True},
    "serve": {"port": 8765, "token": None},
}


def path() -> Path:
    return paths.home() / "config.yaml"


def _merge(base: dict, over: dict) -> dict:
    out = copy.deepcopy(base)
    for k, v in (over or {}).items():
        out[k] = _merge(out[k], v) if isinstance(v, dict) and isinstance(out.get(k), dict) else v
    return out


def load() -> dict[str, Any]:
    p = path()
    data = yaml.safe_load(p.read_text(encoding="utf-8")) if p.exists() else {}
    cfg = _merge(DEFAULTS, data or {})
    if not cfg["serve"].get("token"):
        cfg["serve"]["token"] = secrets.token_urlsafe(24)
    return cfg


def save(cfg: dict[str, Any]) -> Path:
    p = path()
    p.write_text(yaml.safe_dump(cfg, sort_keys=False, allow_unicode=True), encoding="utf-8")
    with contextlib.suppress(OSError):
        p.chmod(0o600)
    return p


def exists() -> bool:
    return path().exists()


def validate_time(value: str) -> str:
    value = value.strip()
    if not TIME_RE.match(value):
        raise ValueError(f"time must be HH:MM (24h), got '{value}'")
    return value


def channel(cfg: dict[str, Any], cid: str) -> dict[str, Any]:
    return cfg.setdefault("channels", {}).setdefault(cid, {"enabled": False})


def enabled_channels(cfg: dict[str, Any]) -> list[str]:
    return [c for c, v in cfg.get("channels", {}).items() if v.get("enabled")]


def channel_time(cfg: dict[str, Any], cid: str) -> str:
    return cfg.get("channels", {}).get(cid, {}).get("time") or cfg["schedule"]["time"]


def apply_settings(cfg: dict[str, Any], settings: dict[str, Any]) -> dict[str, Any]:
    """Apply a settings payload from the report's Settings panel (validated, whitelisted keys only)."""
    if "time" in settings:
        cfg["schedule"]["time"] = validate_time(str(settings["time"]))
    for cid, ch in (settings.get("channels") or {}).items():
        if not re.match(r"^[a-z0-9-]{2,50}$", cid):
            raise ValueError(f"bad channel id {cid!r}")
        target = channel(cfg, cid)
        if "enabled" in ch:
            target["enabled"] = bool(ch["enabled"])
        if ch.get("time"):
            target["time"] = validate_time(str(ch["time"]))
        elif "time" in ch:
            target.pop("time", None)
    return cfg
