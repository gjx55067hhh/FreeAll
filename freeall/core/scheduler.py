"""Decide which channels are due, and install the OS scheduler entry (cron / launchd / Task Scheduler).

Model: one daily run at the user's chosen time (`freeall checkin --due`) plus, optionally, an hourly
catch-up run that picks up cooldown channels (e.g. Dreamina's 24 h timer) and retries failures.
`--due` is idempotent: a channel that already succeeded today, or whose cooldown is not over, is skipped.
"""

from __future__ import annotations

import datetime as dt
import platform
import shlex
import shutil
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from .. import catalog as cat
from . import clock
from . import config as cfgmod
from . import state as st

MARK_BEGIN = "# >>> freeall >>>"
MARK_END = "# <<< freeall <<<"
LAUNCHD_LABEL = "dev.freeall.checkin"
WIN_TASK = "FreeAll\\DailyCheckin"


@dataclass
class Due:
    channel: str
    due: bool
    reason: str
    next_at: dt.datetime | None = None


def _parse_hhmm(s: str) -> dt.time:
    h, m = s.split(":")
    return dt.time(int(h), int(m))


def is_due(
    cid: str,
    offer: cat.Offer | None,
    cfg: dict[str, Any],
    state: dict[str, Any],
    now: dt.datetime | None = None,
    any_time: bool = False,
) -> Due:
    """Is this channel's check-in due now? any_time=True ignores the time-of-day slot (an external agent
    that runs on its own schedule asks "what is still open today?")."""
    now = now or st.now()
    chcfg = cfg.get("channels", {}).get(cid, {})
    if not chcfg.get("enabled"):
        return Due(cid, False, "disabled")
    chstate = state.get("channels", {}).get(cid, {})
    if chstate.get("login_expired"):
        return Due(cid, False, f"login expired — run `freeall login {cid}`")
    at = _parse_hhmm(cfgmod.channel_time(cfg, cid))
    slot = now.replace(hour=at.hour, minute=at.minute, second=0, microsecond=0)
    if not any_time and now < slot:
        return Due(cid, False, f"scheduled at {at:%H:%M}", slot)
    nxt = chstate.get("next_eligible")
    if nxt:
        nxt_dt = clock.to_local(nxt)
        if now < nxt_dt:
            return Due(cid, False, f"cooldown until {nxt_dt:%Y-%m-%d %H:%M}", nxt_dt)
        return Due(cid, True, "cooldown elapsed")
    cadence = (offer.data.get("checkin", {}) if offer else {}).get("cadence", "daily")
    if cadence == "monthly":
        last = chstate.get("last_ok")
        if last and clock.to_local(last).strftime("%Y-%m") == now.strftime("%Y-%m"):
            return Due(cid, False, "already claimed this month")
        return Due(cid, True, "monthly claim")
    if st.done_today(state, cid, day=now.date()):
        return Due(cid, False, "done today")
    if offer is not None and offer.tos == "forbidden":
        return Due(cid, True, "reminder only (site forbids automation)")
    return Due(cid, True, "due")


# ---------------- installers ----------------


def command(python: str | None = None) -> list[str]:
    exe = shutil.which("freeall")
    if exe:
        return [exe, "checkin", "--due", "--quiet"]
    return [python or sys.executable, "-m", "freeall", "checkin", "--due", "--quiet"]


def detect() -> str:
    s = platform.system()
    return {"Darwin": "launchd", "Windows": "schtasks"}.get(s, "cron")


def render_cron(time_hhmm: str, catch_up: bool, cmd: list[str], log: Path) -> str:
    t = _parse_hhmm(time_hhmm)
    c = " ".join(shlex.quote(x) for x in cmd) + f" >> {shlex.quote(str(log))} 2>&1"
    lines = [MARK_BEGIN, f"{t.minute} {t.hour} * * * {c}"]
    if catch_up:
        lines.append(f"{(t.minute + 7) % 60} * * * * {c}")
    lines.append(MARK_END)
    return "\n".join(lines) + "\n"


def merge_crontab(existing: str, block: str) -> str:
    out, skip = [], False
    for line in existing.splitlines():
        if line.strip() == MARK_BEGIN:
            skip = True
            continue
        if line.strip() == MARK_END:
            skip = False
            continue
        if not skip:
            out.append(line)
    body = "\n".join(out).rstrip()
    return (body + "\n" if body else "") + block


def render_launchd(time_hhmm: str, catch_up: bool, cmd: list[str], log: Path) -> str:
    t = _parse_hhmm(time_hhmm)
    args = "\n".join(f"    <string>{x}</string>" for x in cmd)
    intervals = [
        f"    <dict><key>Hour</key><integer>{t.hour}</integer><key>Minute</key><integer>{t.minute}</integer></dict>"
    ]
    if catch_up:
        intervals += [
            f"    <dict><key>Hour</key><integer>{h}</integer><key>Minute</key><integer>{(t.minute + 7) % 60}</integer></dict>"
            for h in range(24)
            if h != t.hour
        ]
    return f"""<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
  <key>Label</key><string>{LAUNCHD_LABEL}</string>
  <key>ProgramArguments</key>
  <array>
{args}
  </array>
  <key>StartCalendarInterval</key>
  <array>
{chr(10).join(intervals)}
  </array>
  <key>StandardOutPath</key><string>{log}</string>
  <key>StandardErrorPath</key><string>{log}</string>
</dict>
</plist>
"""


def render_schtasks(time_hhmm: str, catch_up: bool, cmd: list[str]) -> list[list[str]]:
    tr = subprocess.list2cmdline(cmd)
    cmds = [["schtasks", "/Create", "/F", "/SC", "DAILY", "/ST", time_hhmm, "/TN", WIN_TASK, "/TR", tr]]
    if catch_up:
        cmds.append(["schtasks", "/Create", "/F", "/SC", "HOURLY", "/MO", "1", "/TN", WIN_TASK + "CatchUp", "/TR", tr])
    return cmds


def install(cfg: dict[str, Any], kind: str | None = None, dry_run: bool = False) -> str:
    """Install (or replace) the scheduler entry. Returns a human-readable description."""
    kind = kind or detect()
    time_hhmm = cfg["schedule"]["time"]
    catch_up = bool(cfg["schedule"].get("catch_up", True))
    from .. import paths

    log = paths.home() / "checkin.log"
    cmd = command()
    if kind == "cron":
        block = render_cron(time_hhmm, catch_up, cmd, log)
        if dry_run:
            return block
        cur = subprocess.run(["crontab", "-l"], capture_output=True, text=True)
        existing = cur.stdout if cur.returncode == 0 else ""
        subprocess.run(["crontab", "-"], input=merge_crontab(existing, block), text=True, check=True)
        return f"cron: daily {time_hhmm}" + (" + hourly catch-up" if catch_up else "")
    if kind == "launchd":
        plist = render_launchd(time_hhmm, catch_up, cmd, log)
        if dry_run:
            return plist
        p = Path.home() / "Library" / "LaunchAgents" / f"{LAUNCHD_LABEL}.plist"
        p.parent.mkdir(parents=True, exist_ok=True)
        subprocess.run(["launchctl", "unload", str(p)], capture_output=True)
        p.write_text(plist, encoding="utf-8")
        subprocess.run(["launchctl", "load", str(p)], check=True)
        return f"launchd: {p}"
    if kind == "schtasks":
        cmds = render_schtasks(time_hhmm, catch_up, cmd)
        if dry_run:
            return "\n".join(subprocess.list2cmdline(c) for c in cmds)
        for c in cmds:
            subprocess.run(c, check=True, capture_output=True)
        return f"Task Scheduler: {WIN_TASK} daily {time_hhmm}"
    raise ValueError(f"unknown scheduler '{kind}'")


def uninstall(kind: str | None = None) -> str:
    kind = kind or detect()
    if kind == "cron":
        cur = subprocess.run(["crontab", "-l"], capture_output=True, text=True)
        if cur.returncode == 0:
            subprocess.run(["crontab", "-"], input=merge_crontab(cur.stdout, ""), text=True, check=True)
        return "cron entry removed"
    if kind == "launchd":
        p = Path.home() / "Library" / "LaunchAgents" / f"{LAUNCHD_LABEL}.plist"
        subprocess.run(["launchctl", "unload", str(p)], capture_output=True)
        p.unlink(missing_ok=True)
        return "launchd agent removed"
    if kind == "schtasks":
        for name in (WIN_TASK, WIN_TASK + "CatchUp"):
            subprocess.run(["schtasks", "/Delete", "/F", "/TN", name], capture_output=True)
        return "scheduled tasks removed"
    raise ValueError(kind)
