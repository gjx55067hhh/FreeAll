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
from ..errors import ConfigError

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


_FIX = "Fix or delete it, then run `freeall doctor` (or `freeall init` to write a fresh one)."


def _check_shape(cfg: dict[str, Any], p: Path) -> None:
    """Refuse a config whose sections have the wrong type, with a message that names the bad key."""
    for key in ("profile", "schedule", "agent", "channels", "retry", "browser", "serve"):
        if not isinstance(cfg.get(key), dict):
            raise ConfigError(f"{p}: '{key}' must be a mapping, got {type(cfg.get(key)).__name__}", _FIX)
    for cid, ch in cfg["channels"].items():
        if not isinstance(ch, dict):
            raise ConfigError(
                f"{p}: channels.{cid} must be a mapping like {{enabled: true}}, got {ch!r}",
                _FIX,
            )
        if ch.get("time") and not TIME_RE.match(str(ch["time"])):
            raise ConfigError(f"{p}: channels.{cid}.time must be HH:MM (24h), got {ch['time']!r}", _FIX)
    if not TIME_RE.match(str(cfg["schedule"].get("time") or "")):
        raise ConfigError(f"{p}: schedule.time must be HH:MM (24h), got {cfg['schedule'].get('time')!r}", _FIX)
    if not isinstance(cfg["profile"].get("accept") or [], list):
        raise ConfigError(f"{p}: profile.accept must be a list", _FIX)
    tz = cfg.get("timezone")
    if tz is not None:
        from . import clock

        try:
            clock.validate_tz(str(tz))
        except ValueError as e:
            raise ConfigError(
                f"{p}: {e}", "Set `timezone:` to an IANA name such as Asia/Shanghai, or remove it."
            ) from e


def _hhmm(v: Any) -> Any:
    """YAML 1.1 reads an unquoted 10:30 as the base-60 integer 630; turn it back into "10:30"."""
    if isinstance(v, int) and not isinstance(v, bool) and 0 <= v < 24 * 60:
        return f"{v // 60:02d}:{v % 60:02d}"
    return v


def _fix_times(cfg: dict[str, Any]) -> None:
    if isinstance(cfg.get("schedule"), dict):
        cfg["schedule"]["time"] = _hhmm(cfg["schedule"].get("time"))
    for ch in (cfg.get("channels") or {}).values() if isinstance(cfg.get("channels"), dict) else []:
        if isinstance(ch, dict) and "time" in ch:
            ch["time"] = _hhmm(ch["time"])


def load() -> dict[str, Any]:
    p = path()
    data: Any = {}
    if p.exists():
        try:
            data = yaml.safe_load(p.read_text(encoding="utf-8"))
        except yaml.YAMLError as e:
            first = str(e).strip().splitlines()[0] if str(e).strip() else "invalid YAML"
            raise ConfigError(f"{p} is not valid YAML ({first})", _FIX) from e
        except (OSError, UnicodeDecodeError) as e:
            raise ConfigError(f"cannot read {p}: {e}", _FIX) from e
    if data is None:
        data = {}
    if not isinstance(data, dict):
        raise ConfigError(f"{p} must be a YAML mapping, got {type(data).__name__}", _FIX)
    cfg = _merge(DEFAULTS, data)
    _fix_times(cfg)
    _check_shape(cfg, p)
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
