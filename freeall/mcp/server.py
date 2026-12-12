"""Minimal MCP server (stdio, JSON-RPC 2.0, newline-delimited) with no SDK dependency.

Tools: doctor, list_offers, onboard, onboard_mark, claim, schedule_propose, checkin, plan, record, track, report.
Add to an MCP client as:
    {"command": "freeall-mcp"}        (or: "command": "python", "args": ["-m", "freeall.mcp.server"])
Human-only steps come back as status "needs_human": the agent must ask its user, never improvise.
"""

from __future__ import annotations

import json
import sys
from typing import Any

from .. import __version__, doctor, report
from .. import catalog as cat
from ..core import config as cfgmod
from ..core import external, onboarding, runner, scheduler
from ..core import state as st
from ..core.human import HumanGate

PROTOCOL = "2024-11-05"

TOOLS = [
    {
        "name": "doctor",
        "description": "START HERE. Checks the environment (Python, Playwright, scheduler, config, timezone) and returns "
        "ordered next steps with exact commands and the questions to ask the user (ask_user).",
        "inputSchema": {
            "type": "object",
            "properties": {
                "agent": {"type": "string", "enum": list(doctor.AGENTS)},
                "browser": {"type": "string", "enum": list(doctor.BROWSERS)},
            },
        },
    },
    {
        "name": "onboard",
        "description": "The sign-up queue: counts per state (pending, signed_up, failed, needs_human, skipped), every "
        "eligible offer with what it gives, needs, region and cadence, and `next`: the offer to sign up for now.",
        "inputSchema": {
            "type": "object",
            "properties": {"status": {"type": "string", "enum": list(onboarding.STATES)}},
        },
    },
    {
        "name": "onboard_mark",
        "description": "Record how a sign-up went. status: signed_up | failed (reason required) | needs_human (steps: "
        "phone, card, id, captcha, approval...) | skipped | pending (reset). Check-ins only start once signed_up; "
        "a failed sign-up is retried after 1 day, then 3 days, and gives up after 3 tries.",
        "inputSchema": {
            "type": "object",
            "required": ["offer_id", "status"],
            "properties": {
                "offer_id": {"type": "string"},
                "status": {"type": "string", "enum": list(onboarding.STATES)},
                "reason": {"type": "string"},
                "steps": {"type": "array", "items": {"type": "string"}},
                "account": {"type": "string", "description": "which of the user's accounts (email/handle)"},
            },
        },
    },
    {
        "name": "schedule_propose",
        "description": "The recommended daily schedule (default 09:10 local, catch-up, retry cap, second pass for "
        "cooldown channels) and the question to ask the user before installing it with `freeall schedule`.",
        "inputSchema": {"type": "object", "properties": {}},
    },
    {
        "name": "list_offers",
        "description": "List high-value official free offers in the FreeAll catalog. "
        "Filter by category (one-time, daily-checkin, evergreen) and by the user's eligibility.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "category": {"type": "string", "enum": list(cat.CATEGORIES)},
                "group": {"type": "string", "enum": list(cat.GROUPS)},
                "eligible_only": {"type": "boolean", "default": False},
                "min_tier": {"type": "string", "enum": ["S", "A", "B"]},
            },
        },
    },
    {
        "name": "claim",
        "description": "Start claiming an offer by following its SOP. Email-only steps may be automated; "
        "phone, card, ID, captcha and OAuth steps return needs_human and MUST be done by the user.",
        "inputSchema": {"type": "object", "required": ["offer_id"], "properties": {"offer_id": {"type": "string"}}},
    },
    {
        "name": "checkin",
        "description": "Run daily check-ins for enabled channels (or the given ones). "
        "Returns per-channel status: ok, already, reminder, login_expired, needs_human, failed, skipped.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "channels": {"type": "array", "items": {"type": "string"}},
                "due_only": {"type": "boolean", "default": True},
            },
        },
    },
    {
        "name": "plan",
        "description": "Today's check-in work list for an agent that does check-ins with its own browser: each "
        "enabled channel, whether it is due, the URL, the account to use and how to claim. Then call record.",
        "inputSchema": {"type": "object", "properties": {"respect_time": {"type": "boolean", "default": False}}},
    },
    {
        "name": "record",
        "description": "Record the outcome of a check-in / claim / balance read the agent or user did itself. "
        "status: ok, already, failed, needs_user, login_expired, reminder. Never pass secret values.",
        "inputSchema": {
            "type": "object",
            "required": ["offer_id", "status"],
            "properties": {
                "offer_id": {"type": "string"},
                "status": {"type": "string"},
                "action": {"type": "string", "enum": ["checkin", "claim", "balance"], "default": "checkin"},
                "gained": {"type": "number"},
                "balance": {"type": "number"},
                "unit": {"type": "string"},
                "streak": {"type": "integer"},
                "next_eligible": {"type": "string", "description": "ISO time the next claim opens"},
                "expires": {"type": "string"},
                "note": {"type": "string"},
                "at": {"type": "string", "description": "ISO time it happened (default now)"},
                "via": {"type": "string", "enum": ["agent", "human", "adapter"], "default": "agent"},
            },
        },
    },
    {
        "name": "track",
        "description": "Keep the facts about an offer the user holds: account, where to use it, account_status "
        "(active, pending, needs_user, blocked, expired, closed), expiry, balance, note. "
        "credential_ref is a password-manager reference, never the secret.",
        "inputSchema": {
            "type": "object",
            "required": ["offer_id"],
            "properties": {
                "offer_id": {"type": "string"},
                "account": {"type": "string"},
                "where": {"type": "string"},
                "credential_ref": {"type": "string"},
                "account_status": {"type": "string"},
                "claimed": {"type": "string"},
                "expires": {"type": "string"},
                "balance": {"type": "number"},
                "unit": {"type": "string"},
                "note": {"type": "string"},
                "enabled": {"type": "boolean"},
            },
        },
    },
    {
        "name": "report",
        "description": "Generate the HTML report (today, or a past `date`) and return its path plus a summary, "
        "what needs the user, onboarding counts and things to use before they end.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "date": {"type": "string", "description": "YYYY-MM-DD (default today)"},
                "lang": {"type": "string", "enum": ["en", "zh"]},
            },
        },
    },
]


def _list_offers(args: dict[str, Any]) -> Any:
    offers = [o for o in cat.load() if not o.is_expired()]
    if args.get("eligible_only"):
        prof = cfgmod.load()["profile"]
        offers = cat.eligible(offers, prof.get("region"), prof.get("accept", []), prof.get("min_tier", "B"))
    if args.get("category"):
        offers = [o for o in offers if o.category == args["category"]]
    if args.get("group"):
        offers = [o for o in offers if o.group == args["group"]]
    if args.get("min_tier"):
        offers = [o for o in offers if cat.TIER_ORDER[o.tier] <= cat.TIER_ORDER[args["min_tier"]]]
    return [o.summary() for o in offers]


def _doctor(args: dict[str, Any]) -> Any:
    return doctor.run(args.get("agent"), args.get("browser"))


def _queue() -> dict[str, Any]:
    cfg, state = cfgmod.load(), st.load()
    prof = cfg["profile"]
    offers = cat.load()
    elig = {o.id for o in cat.eligible(offers, prof.get("region"), prof.get("accept", []), prof.get("min_tier", "B"))}
    return onboarding.queue(state, offers, elig)


def _onboard(args: dict[str, Any]) -> Any:
    q = _queue()
    if args.get("status"):
        q["items"] = [i for i in q["items"] if i["status"] == args["status"]]
    return q


def _onboard_mark(args: dict[str, Any]) -> Any:
    o = cat.get(args["offer_id"])
    cfg, state = cfgmod.load(), st.load()
    rec = onboarding.mark(
        state, o, args["status"], reason=args.get("reason"), steps=args.get("steps"), account=args.get("account")
    )
    if rec["status"] == "signed_up" and o.category == "daily-checkin":
        cfgmod.channel(cfg, o.id)["enabled"] = True
    st.save(state)
    cfgmod.save(cfg)
    return rec | {"next": _queue()["next"]}


def _schedule_propose(args: dict[str, Any]) -> Any:
    return scheduler.propose(cfgmod.load(), st.load())


def _claim(args: dict[str, Any]) -> Any:
    o = cat.get(args["offer_id"])
    cfg, state = cfgmod.load(), st.load()
    res = runner.run_action("claim", o, cfg, state, HumanGate(False), headless=False)
    st.save(state)
    res["human_steps"] = sorted(set(o.requirements) & {"phone", "card", "id"})
    return res


def _checkin(args: dict[str, Any]) -> Any:
    cfg = cfgmod.load()
    return runner.checkin(args.get("channels") or None, cfg, HumanGate(False), due_only=args.get("due_only", True))


def _report(args: dict[str, Any]) -> Any:
    when = report.end_of_day(args["date"]) if args.get("date") else None
    ctx = report.build_context(cfgmod.load(), st.load(), now=when)
    if args.get("lang") in {"en", "zh"}:
        ctx["lang"] = args["lang"]
    p = report.write(ctx)
    return {
        "path": str(p),
        "summary": ctx["summary"],
        "needs_you": ctx["needs"],
        "onboarding": ctx["onboard"]["counts"],
        "needs_human": ctx["human"],
        "use_soon": [{"id": u["id"], "days": u["days"]} for u in ctx["use_soon"]],
        "expiring": [{"id": e["id"], "days": e["days"]} for e in ctx["expiring"]],
        "new": [n["id"] for n in ctx["new"]],
    }


def _plan(args: dict[str, Any]) -> Any:
    return external.plan(cfgmod.load(), st.load(), any_time=not args.get("respect_time", False))


def _record(args: dict[str, Any]) -> Any:
    args = dict(args)
    o = cat.get(args.pop("offer_id"))
    state = st.load()
    res = external.record(state, o, **args)
    st.save(state)
    return res


def _track(args: dict[str, Any]) -> Any:
    args = dict(args)
    o = cat.get(args.pop("offer_id"))
    enable = args.pop("enabled", None)
    cfg, state = cfgmod.load(), st.load()
    res = external.track(state, cfg, o, enable=enable, **args)
    st.save(state)
    cfgmod.save(cfg)
    return res


HANDLERS = {
    "doctor": _doctor,
    "onboard": _onboard,
    "onboard_mark": _onboard_mark,
    "schedule_propose": _schedule_propose,
    "list_offers": _list_offers,
    "claim": _claim,
    "checkin": _checkin,
    "plan": _plan,
    "record": _record,
    "track": _track,
    "report": _report,
}


def handle(msg: dict[str, Any]) -> dict[str, Any] | None:
    method, mid = msg.get("method"), msg.get("id")
    if mid is None:  # notification (e.g. notifications/initialized)
        return None
    try:
        if method == "initialize":
            result: Any = {
                "protocolVersion": PROTOCOL,
                "capabilities": {"tools": {}},
                "serverInfo": {"name": "freeall", "version": __version__},
            }
        elif method == "ping":
            result = {}
        elif method == "tools/list":
            result = {"tools": TOOLS}
        elif method == "tools/call":
            params = msg.get("params") or {}
            name = params.get("name")
            if name not in HANDLERS:
                return {"jsonrpc": "2.0", "id": mid, "error": {"code": -32602, "message": f"unknown tool {name}"}}
            try:
                data = HANDLERS[name](params.get("arguments") or {})
                result = {"content": [{"type": "text", "text": json.dumps(data, ensure_ascii=False, default=str)}]}
            except Exception as e:  # tool errors are results, not protocol errors
                from ..errors import FreeAllError

                if isinstance(e, FreeAllError):
                    text = json.dumps(e.to_json(), ensure_ascii=False)
                elif isinstance(e, ValueError):
                    text = json.dumps({"status": "error", "error": "invalid", "message": str(e)}, ensure_ascii=False)
                else:
                    text = f"{type(e).__name__}: {e}"
                result = {"content": [{"type": "text", "text": text}], "isError": True}
        else:
            return {"jsonrpc": "2.0", "id": mid, "error": {"code": -32601, "message": f"method not found: {method}"}}
    except Exception as e:
        return {"jsonrpc": "2.0", "id": mid, "error": {"code": -32603, "message": str(e)}}
    return {"jsonrpc": "2.0", "id": mid, "result": result}


def main() -> None:
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        try:
            msg = json.loads(line)
        except json.JSONDecodeError:
            sys.stdout.write(
                json.dumps({"jsonrpc": "2.0", "id": None, "error": {"code": -32700, "message": "parse error"}}) + "\n"
            )
            sys.stdout.flush()
            continue
        resp = handle(msg)
        if resp is not None:
            sys.stdout.write(json.dumps(resp, ensure_ascii=False) + "\n")
            sys.stdout.flush()


if __name__ == "__main__":
    main()
