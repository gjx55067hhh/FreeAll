"""Run history, balances, streaks and to-dos at ~/.freeall/state.json."""

from __future__ import annotations

import datetime as dt
import json
from pathlib import Path
from typing import Any

from .. import paths
from . import clock

MAX_RUNS = 2000


def path() -> Path:
    return paths.home() / "state.json"


def now() -> dt.datetime:
    return clock.now()


def load(p: Path | None = None) -> dict[str, Any]:
    p = p or path()
    if p.exists():
        return json.loads(p.read_text(encoding="utf-8"))
    return {"runs": [], "channels": {}, "todos": [], "signups": {}}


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
    ts = ts_s
    ch = state["channels"].setdefault(channel, {})
    newer = any(r["channel"] == channel and clock.to_local(r["ts"]) > when for r in runs)
    if newer:  # an older result arriving late must not overwrite newer balances or todos
        return
    status = result.get("status")
    if status in {"ok", "already"}:
        ch["last_ok"] = ts
        ch.pop("login_expired", None)
        resolve_todo(state, channel, "login")
        if action == "checkin":
            resolve_todo(state, channel, "human")
    if status == "login_expired":
        ch["login_expired"] = ts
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
