"""`freeall doctor`: check the environment and print the exact next steps for this user and their agent.

The whole newcomer flow is:

    0. doctor / init   which agent, which browser, which OS; install what is missing
    1. onboard         sign up for offers one by one (pending -> signed_up | failed | needs_human | skipped)
    2. schedule        pick the daily time (default 09:10 local) and install it
    3. daily           check in (FreeAll's browser, or the agent's own browser + `record`), report updates itself
"""

from __future__ import annotations

import os
import platform
import shutil
import sys
import tempfile
from pathlib import Path
from typing import Any

from . import __version__, paths
from . import catalog as cat
from .core import clock, onboarding
from .core import config as cfgmod
from .core import state as st
from .errors import ConfigError, StateError

AGENTS = ("claude-code", "codex", "cursor", "gemini-cli", "mcp", "other")
BROWSERS = ("playwright", "agent")

AGENT_LABEL = {
    "claude-code": "Claude Code",
    "codex": "Codex CLI",
    "cursor": "Cursor",
    "gemini-cli": "Gemini CLI",
    "mcp": "an MCP client",
    "other": "your agent",
}

#: how to register the MCP server, per agent (the agent can also just run the CLI with --json)
MCP_SETUP = {
    "claude-code": {"command": "claude mcp add freeall -- freeall-mcp"},
    "codex": {
        "file": "~/.codex/config.toml",
        "snippet": '[mcp_servers.freeall]\ncommand = "freeall-mcp"',
    },
    "cursor": {
        "file": ".cursor/mcp.json (project) or ~/.cursor/mcp.json (global)",
        "snippet": '{"mcpServers": {"freeall": {"command": "freeall-mcp"}}}',
    },
    "gemini-cli": {
        "file": "~/.gemini/settings.json",
        "snippet": '{"mcpServers": {"freeall": {"command": "freeall-mcp"}}}',
    },
    "mcp": {"snippet": '{"mcpServers": {"freeall": {"command": "freeall-mcp"}}}'},
    "other": {"note": "No MCP needed: run the `freeall` CLI with --json and follow AGENTS.md."},
}


def _check(cid: str, ok: bool, detail: str, fix: str | None = None, required: bool = True) -> dict[str, Any]:
    return {"id": cid, "ok": ok, "required": required, "detail": detail, "fix": None if ok else fix}


def _playwright() -> tuple[bool, bool, str]:
    """(module installed, chromium downloaded, detail)"""
    try:
        import playwright  # noqa: F401
    except ImportError:
        return False, False, "Playwright is not installed"
    roots = [os.environ.get("PLAYWRIGHT_BROWSERS_PATH")]
    home = Path.home()
    roots += [
        str(home / ".cache" / "ms-playwright"),
        str(home / "Library" / "Caches" / "ms-playwright"),
        str(Path(os.environ.get("LOCALAPPDATA", home)) / "ms-playwright"),
    ]
    for r in roots:
        if r and Path(r).is_dir() and any(p.name.startswith("chromium") for p in Path(r).iterdir()):
            return True, True, f"Playwright + Chromium found ({r})"
    return True, False, "Playwright installed, Chromium not downloaded"


def _scheduler_available() -> tuple[str, bool]:
    s = platform.system()
    if s == "Darwin":
        return "launchd", shutil.which("launchctl") is not None
    if s == "Windows":
        return "schtasks", shutil.which("schtasks") is not None
    return "cron", shutil.which("crontab") is not None


def _writable(p: Path) -> bool:
    try:
        with tempfile.NamedTemporaryFile(dir=p, prefix=".probe-", delete=True):
            return True
    except OSError:
        return False


def run(agent: str | None = None, browser: str | None = None) -> dict[str, Any]:
    cfg_error: ConfigError | None = None
    try:
        cfg = cfgmod.load() if cfgmod.exists() else None
    except ConfigError as e:  # doctor is where a broken config gets diagnosed, not where it crashes
        cfg, cfg_error = None, e
    ag = cfg.get("agent", {}) if cfg else {}
    agent = agent or ag.get("name")
    browser = browser or ag.get("browser")
    home = paths.home()
    checks: list[dict[str, Any]] = []
    py_ok = sys.version_info >= (3, 11)
    checks.append(_check("python", py_ok, f"Python {platform.python_version()}", "Install Python 3.11 or newer"))
    checks.append(
        _check("home", _writable(home), f"FREEALL_HOME = {home}", f"Make {home} writable or set FREEALL_HOME")
    )
    checks.append(
        _check(
            "config",
            cfg is not None,
            "config.yaml found" if cfg else (cfg_error.message if cfg_error else "not set up yet"),
            (cfg_error.hint if cfg_error else None) or "freeall init",
        )
    )
    tz = clock.tz_name()
    tz_ok = True
    if tz:
        try:
            clock.validate_tz(tz)
        except ValueError:
            tz_ok = False
    checks.append(
        _check(
            "timezone",
            bool(tz) and tz_ok,
            (f"timezone {tz}" if tz_ok else f"unknown timezone '{tz}'")
            if tz
            else "no timezone set: 'today' follows the machine clock",
            "freeall init --yes --timezone Area/City",
            required=bool(tz) and not tz_ok,
        )
    )
    pw_mod, pw_browser, pw_detail = _playwright()
    need_pw = browser != "agent"
    checks.append(
        _check(
            "playwright",
            pw_mod and pw_browser,
            pw_detail,
            'pip install "freeall[browser]" && python -m playwright install chromium',
            required=need_pw,
        )
    )
    kind, sched_ok = _scheduler_available()
    checks.append(
        _check(
            "scheduler",
            sched_ok or browser == "agent",
            f"{kind} available" if sched_ok else f"{kind} not found",
            "Use your agent's own scheduler (freeall schedule --propose) or install cron",
            required=browser != "agent",
        )
    )
    mcp_ok = shutil.which("freeall-mcp") is not None
    checks.append(
        _check(
            "mcp",
            mcp_ok,
            "freeall-mcp on PATH" if mcp_ok else "freeall-mcp not on PATH",
            "Reinstall with pip so the freeall-mcp script lands on PATH",
            required=agent not in (None, "other"),
        )
    )

    state_error: StateError | None = None
    try:
        state = st.load()
    except StateError as e:
        state, state_error = {"runs": [], "channels": {}, "todos": [], "signups": {}}, e
    checks.append(
        _check(
            "state",
            state_error is None,
            "state.json readable" if state_error is None else state_error.message,
            state_error.hint if state_error else None,
        )
    )
    steps: list[dict[str, Any]] = []

    def step(sid: str, done: bool, title: str, command: str, ask: str | None = None, optional: bool = False) -> None:
        steps.append(
            {"id": sid, "done": done, "optional": optional, "title": title, "command": command, "ask_user": ask}
        )

    for c in checks:
        if c["required"] and not c["ok"] and (c["id"] != "config" or cfg_error):
            step(f"fix-{c['id']}", False, f"Fix: {c['detail']}", c["fix"] or "")
    step(
        "choose-agent",
        bool(agent and browser),
        "Tell FreeAll which agent and browser you use",
        "freeall init --yes --agent claude-code|codex|cursor|gemini-cli|mcp|other --browser playwright|agent",
        ask="Which agent runs FreeAll for you, and should it use its own browser or FreeAll's local Playwright?",
    )
    if agent and agent != "other":
        setup = MCP_SETUP.get(agent, MCP_SETUP["mcp"])
        cmd = setup.get("command") or f"add to {setup.get('file', 'your MCP config')}: {setup.get('snippet')}"
        step("mcp", False, f"Optional: register the MCP server in {AGENT_LABEL.get(agent, agent)}", cmd, optional=True)
    prof = (cfg or {}).get("profile", {})
    step(
        "init",
        cfg is not None and bool(prof.get("accept")) and bool(tz),
        "Profile: emails, country, timezone, what you can provide",
        "freeall init --yes --email you@example.com --region US --timezone America/New_York "
        "--accept email,github,google",
        ask="Which email do you sign up with, which country and timezone are you in, and which of these can you "
        "provide yourself: GitHub, Google, phone, card, ID?",
    )
    elig = (
        {o.id for o in cat.eligible(cat.load(), prof.get("region"), prof.get("accept", []), prof.get("min_tier", "B"))}
        if cfg
        else set()
    )
    q = onboarding.queue(state, cat.load(), elig) if cfg else {"counts": {}, "next": None, "done": 0}
    step(
        "onboard",
        bool(cfg) and q["next"] is None,
        f"Sign up for offers ({q.get('done', 0)} signed up, {q['counts'].get('pending', 0)} pending, "
        f"{q['counts'].get('failed', 0)} failed, {q['counts'].get('needs_human', 0)} waiting on you)",
        "freeall onboard next --json   then   freeall onboard mark <id> --status signed_up|failed|needs_human|skipped",
    )
    sched = (cfg or {}).get("schedule", {})
    step(
        "schedule",
        bool(sched.get("installed")),
        "Daily schedule (default 09:10 local)",
        "freeall schedule --propose --json   then   freeall schedule --time HH:MM --yes --json",
        ask=f"Shall I run your daily check-in at {sched.get('time') or cfgmod.DEFAULT_TIME} every day?",
    )
    daily = (
        "freeall plan --json -> check in with your browser -> freeall record <id> --status ... -> freeall report --json"
        if browser == "agent"
        else "freeall checkin --due --json   (the schedule runs this; it refreshes the report)"
    )
    step("daily", False, "Every day: check in and refresh the report", daily)
    required_ok = all(c["ok"] for c in checks if c["required"])
    nxt = next((s for s in steps if not s["done"] and not s["optional"]), None)
    return {
        "status": "ok" if required_ok else "needs_setup",
        "version": __version__,
        "os": f"{platform.system()} {platform.release()}",
        "python": platform.python_version(),
        "home": str(home),
        "agent": agent,
        "browser": browser,
        "checks": checks,
        "steps": steps,
        "next": nxt,
        "mcp_setup": MCP_SETUP.get(agent or "mcp"),
    }


def format_text(rep: dict[str, Any]) -> str:
    lines = [f"FreeAll {rep['version']} · {rep['os']} · Python {rep['python']}", f"Home: {rep['home']}", ""]
    for c in rep["checks"]:
        mark = "ok  " if c["ok"] else ("FAIL" if c["required"] else "warn")
        lines.append(f"  [{mark}] {c['id']:<11} {c['detail']}" + (f"\n         fix: {c['fix']}" if c["fix"] else ""))
    lines.append("")
    lines.append("Next steps:")
    for i, s in enumerate(rep["steps"], 1):
        lines.append(f"  {'✓ ' if s['done'] else str(i) + '.'} {s['title']}")
        if not s["done"]:
            lines.append(f"     $ {s['command']}")
            if s.get("ask_user"):
                lines.append(f"     ask: {s['ask_user']}")
    return "\n".join(lines)
