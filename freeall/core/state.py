"""Run history, balances, streaks and to-dos at ~/.freeall/state.json."""

from __future__ import annotations

import datetime as dt
import json
from pathlib import Path
from typing import Any

from .. import paths
from ..errors import StateError
from . import clock

MAX_RUNS = 2000


def path() -> Path:
    return paths.home() / "state.json"


def now() -> dt.datetime:
    return clock.now()


_SHAPE: dict[str, type] = {"runs": list, "channels": dict, "todos": list, "signups": dict}


def load(p: Path | None = None) -> dict[str, Any]:
    p = p or path()
    if not p.exists():
        return {"runs": [], "channels": {}, "todos": [], "signups": {}}
    fix = f"Restore {p.name} from a backup, or move it aside to start fresh (your config is kept)."
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
    except json.JSONDecodeError as e:
        raise StateError(f"{p} is not valid JSON (line {e.lineno}, column {e.colno}: {e.msg})", fix) from e
    except (OSError, UnicodeDecodeError) as e:
        raise StateError(f"cannot read {p}: {e}", fix) from e
    if not isinstance(data, dict):
        raise StateError(f"{p} must hold a JSON object, got {type(data).__name__}", fix)
    for key, kind in _SHAPE.items():
        data.setdefault(key, kind())
        if not isinstance(data[key], kind):
            raise StateError(f"{p}: '{key}' must be a {kind.__name__}, got {type(data[key]).__name__}", fix)
    for i, r in enumerate(data["runs"]):
        if not isinstance(r, dict) or not {"ts", "channel", "action"} <= set(r):
            raise StateError(f"{p}: runs[{i}] needs ts, channel and action", fix)
    return data


def save(state: dict[str, Any], p: Path | None = None) -> None:
    p = p or path()
    state["runs"] = state["runs"][-MAX_RUNS:]
    tmp = p.with_suffix(".tmp")
    tmp.write_text(json.dumps(state, ensure_ascii=False, indent=1), encoding="utf-8")
    tmp.replace(p)


def record(
    state: dict[str, Any], channel: str, action: str, result: dict[str, Any], ts: dt.datetime | None = None
) -> None:
    when = ts or now()
    ts_s = when.isoformat(timespec="seconds")
    runs = state["runs"]
    runs.append({"ts": ts_s, "channel": channel, "action": action, **result})
    if len(runs) > 1 and clock.to_local(runs[-2]["ts"]) > when:  # back-filled: keep runs in time order
        runs.sort(key=lambda r: clock.to_local(r["ts"]))
    ch = state["channels"].setdefault(channel, {})
    newer = any(r["channel"] == channel and clock.to_local(r["ts"]) > when for r in runs)
    if newer:  # an older result arriving late must not overwrite newer balances or todos
        return
    status = result.get("status")
    if status in {"ok", "already"}:
        ch["last_ok"] = ts_s
        ch.pop("login_expired", None)
        resolve_todo(state, channel, "login")
        if action == "checkin":
            resolve_todo(state, channel, "human")
    if status == "login_expired":
        ch["login_expired"] = ts_s
        add_todo(state, channel, "login", f"Session expired: run `freeall login {channel}`")
    if status == "needs_human":
        add_todo(state, channel, "human", result.get("message") or "Needs a human step")
    for key in ("balance", "unit", "streak", "next_eligible", "expires"):
        if result.get(key) is not None:
            ch[key] = result[key]


def add_todo(state: dict[str, Any], channel: str, kind: str, text: str) -> None:
    for t in state["todos"]:
        if t["channel"] == channel and t["kind"] == kind and not t.get("done"):
            t["text"] = text
            return
    state["todos"].append(
        {"channel": channel, "kind": kind, "text": text, "since": now().isoformat(timespec="seconds")}
    )


def resolve_todo(state: dict[str, Any], channel: str, kind: str) -> None:
    for t in state["todos"]:
        if t["channel"] == channel and t["kind"] == kind:
            t["done"] = True


def runs_on(state: dict[str, Any], day: dt.date, tz: dt.tzinfo | None = None) -> list[dict[str, Any]]:
    """Runs whose time falls on `day` on the user's clock (or on `tz`'s clock when given)."""

    def local(ts: str) -> dt.datetime:
        return dt.datetime.fromisoformat(ts).astimezone(tz) if tz else clock.to_local(ts)

    return [r for r in state["runs"] if local(r["ts"]).date() == day]


def done_today(
    state: dict[str, Any],
    channel: str,
    action: str = "checkin",
    day: dt.date | None = None,
    statuses: frozenset[str] = frozenset({"ok", "already"}),
    count: bool = False,
) -> Any:
    """True when the channel has a run with one of `statuses` on `day` (or how many, with count=True)."""
    day = day or now().date()
    n = sum(
        1
        for r in runs_on(state, day)
        if r["channel"] == channel and r["action"] == action and r.get("status") in statuses
    )
    return n if count else n > 0
