"""Run history, balances, streaks and to-dos at ~/.freeall/state.json."""

from __future__ import annotations

import datetime as dt
import json
from pathlib import Path
from typing import Any

from .. import paths

MAX_RUNS = 2000


def path() -> Path:
    return paths.home() / "state.json"


def now() -> dt.datetime:
    return dt.datetime.now(dt.UTC).astimezone()


def load(p: Path | None = None) -> dict[str, Any]:
    p = p or path()
    if p.exists():
        return json.loads(p.read_text(encoding="utf-8"))
    return {"runs": [], "channels": {}, "todos": []}


def save(state: dict[str, Any], p: Path | None = None) -> None:
    p = p or path()
    state["runs"] = state["runs"][-MAX_RUNS:]
    tmp = p.with_suffix(".tmp")
    tmp.write_text(json.dumps(state, ensure_ascii=False, indent=1), encoding="utf-8")
    tmp.replace(p)


def record(state: dict[str, Any], channel: str, action: str, result: dict[str, Any]) -> None:
    ts = now().isoformat(timespec="seconds")
    state["runs"].append({"ts": ts, "channel": channel, "action": action, **result})
    ch = state["channels"].setdefault(channel, {})
    status = result.get("status")
    if status in {"ok", "already"}:
        ch["last_ok"] = ts
        ch.pop("login_expired", None)
        resolve_todo(state, channel, "login")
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


def runs_on(state: dict[str, Any], day: dt.date) -> list[dict[str, Any]]:
    return [r for r in state["runs"] if dt.datetime.fromisoformat(r["ts"]).date() == day]


def done_today(
    state: dict[str, Any],
    channel: str,
    action: str = "checkin",
    day: dt.date | None = None,
    statuses: frozenset[str] = frozenset({"ok", "already"}),
) -> bool:
    day = day or now().date()
    return any(
        r["channel"] == channel and r["action"] == action and r.get("status") in statuses for r in runs_on(state, day)
    )
