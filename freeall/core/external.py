"""The external-agent path: any agent does the claim / check-in itself, FreeAll keeps the books.

FreeAll's own adapters drive a local Playwright browser. Many agents already have a browser of their own
(hosted browser agents, computer-use models, a human with a phone). They use FreeAll like this:

    freeall plan --json                      # what is due today, where, how, with which account
    ... the agent does each check-in itself ...
    freeall record pixai --status ok --gained 10000 --balance 53000 --unit credits --streak 2
    freeall report --json                    # today's HTML report

`track` keeps account facts (which account, where to use it, status, expiry) for every offer the user holds,
including one-time claims and evergreen tiers. `import` takes both in one JSON file.

Never pass secret values. Fields that look like API keys, tokens, passwords or redeem codes are refused;
store those in your password manager and give FreeAll a reference (a vault item id or name) instead.
"""

from __future__ import annotations

import datetime as dt
import re
from typing import Any

from .. import catalog as cat
from . import clock, scheduler
from . import config as cfgmod
from . import state as st

ACTIONS = ("checkin", "claim", "balance")

#: run statuses (the same vocabulary adapters use) plus friendly aliases for agents
STATUS_ALIASES = {
    "ok": "ok",
    "success": "ok",
    "done": "ok",
    "claimed": "ok",
    "already": "already",
    "already_claimed": "already",
    "failed": "failed",
    "error": "failed",
    "needs_user": "needs_human",
    "needs_human": "needs_human",
    "login_expired": "login_expired",
    "reminder": "reminder",
    "skipped": "skipped",
    "not_supported": "not_supported",
}

#: account statuses for `track`
ACCOUNT_STATUSES = ("active", "pending", "needs_user", "blocked", "expired", "closed")

SECRET_PATTERNS = [
    re.compile(r"\b(sk|pk|rk)-[A-Za-z0-9_-]{16,}"),
    re.compile(r"\bsk-or-v1-[a-f0-9]{16,}"),
    re.compile(r"\b(ghp|gho|ghu|ghs|github_pat)_[A-Za-z0-9_]{20,}"),
    re.compile(r"\bAKIA[0-9A-Z]{16}\b"),
    re.compile(r"\bAIza[0-9A-Za-z_-]{30,}"),
    re.compile(r"\bxox[abpr]-[A-Za-z0-9-]{10,}"),
    re.compile(r"\beyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}"),  # JWT
    re.compile(r"\b[A-Z0-9]{4,5}(?:-[A-Z0-9]{4,5}){3,}\b"),  # redeem / licence codes like XXXXX-XXXXX-XXXXX-XXXXX
    re.compile(r"(?i)\b(password|passwd|pwd|api[_-]?key|secret|token)\s*[:=]\s*\S{6,}"),
]
UUID_RE = re.compile(r"\b[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}\b", re.I)
LONG_TOKEN = re.compile(r"[A-Za-z0-9_\-]{36,}")


class SecretLeak(ValueError):
    """A field looked like a secret value. Store a reference, not the secret."""


def looks_secret(text: str) -> bool:
    if any(p.search(text) for p in SECRET_PATTERNS):
        return True
    for m in LONG_TOKEN.finditer(UUID_RE.sub("", text)):
        tok = m.group(0)
        if re.search(r"\d", tok) and re.search(r"[A-Za-z]", tok) and not tok.startswith("http"):
            return True
    return False


def guard(fields: dict[str, Any]) -> None:
    for k, v in fields.items():
        if isinstance(v, str) and looks_secret(v):
            raise SecretLeak(
                f"'{k}' looks like a secret value (key, token, password or redeem code). "
                "Keep it in your password manager and pass a reference such as a vault item id."
            )


def normalize_status(s: str) -> str:
    key = s.strip().lower().replace("-", "_")
    if key not in STATUS_ALIASES:
        raise ValueError(f"unknown status '{s}'; use one of: {', '.join(sorted(set(STATUS_ALIASES)))}")
    return STATUS_ALIASES[key]


#: how far ahead of the clock a back-dated `--at` may be (clock skew between machines), no more
FUTURE_SLACK = dt.timedelta(minutes=5)


def parse_at(at: str | None) -> dt.datetime:
    """When a result happened. Refuses unparseable and future times (a result can't be recorded ahead of time)."""
    now = clock.now()
    if not at:
        return now
    try:
        when = clock.to_local(at)
    except ValueError as e:
        raise ValueError(f"--at must be an ISO time such as 2026-12-12T09:15:00+08:00, got '{at}'") from e
    if when > now + FUTURE_SLACK:
        raise ValueError(
            f"--at {when.isoformat(timespec='minutes')} is in the future (now {now.isoformat(timespec='minutes')}); "
            "record a result after it happened"
        )
    return when


def _num(v: Any) -> float | None:
    if v is None or v == "":
        return None
    if isinstance(v, int | float):
        return float(v)
    return float(str(v).replace(",", "").strip())


def record(
    state: dict[str, Any],
    offer: cat.Offer,
    status: str,
    action: str = "checkin",
    gained: Any = None,
    balance: Any = None,
    unit: str | None = None,
    streak: Any = None,
    next_eligible: str | None = None,
    expires: str | None = None,
    note: str | None = None,
    at: str | None = None,
    via: str = "agent",
) -> dict[str, Any]:
    """Record the outcome of a claim / check-in / balance read that someone else performed."""
    if action not in ACTIONS:
        raise ValueError(f"action must be one of {', '.join(ACTIONS)}")
    guard({"note": note or "", "unit": unit or "", "expires": expires or "", "next_eligible": next_eligible or ""})
    status = normalize_status(status)
    when = parse_at(at)
    result: dict[str, Any] = {"status": status, "message": note or "", "via": via}
    for key, val in (("gained", _num(gained)), ("balance", _num(balance)), ("streak", _num(streak))):
        if val is not None:
            result[key] = int(val) if key == "streak" else val
    if unit:
        result["unit"] = unit
    if expires:
        result["expires"] = expires
    chk = offer.data.get("checkin", {})
    if next_eligible:
        result["next_eligible"] = clock.to_local(next_eligible).isoformat(timespec="minutes")
    elif action == "checkin" and status == "ok" and chk.get("cadence") == "cooldown" and chk.get("cooldown_hours"):
        result["next_eligible"] = (when + dt.timedelta(hours=float(chk["cooldown_hours"]))).isoformat(
            timespec="minutes"
        )
    st.record(state, offer.id, action, result, ts=when)
    latest = not any(r["channel"] == offer.id and clock.to_local(r["ts"]) > when for r in state["runs"])
    if latest and result.get("balance") is not None:
        state["channels"][offer.id]["as_of"] = when.isoformat(timespec="seconds")
    if latest and status == "needs_human":
        state["channels"][offer.id]["account_status"] = "needs_user"
    return {"channel": offer.id, "action": action, "ts": when.isoformat(timespec="seconds"), **result}


TRACK_FIELDS = ("account", "where", "credential_ref", "account_status", "claimed", "expires", "balance", "unit", "note")


def track(
    state: dict[str, Any], cfg: dict[str, Any], offer: cat.Offer, enable: bool | None = None, **fields: Any
) -> dict[str, Any]:
    """Upsert what the user holds for one offer: account, where to use it, status, expiry, balance, note.

    Daily check-in offers you track are enabled for `plan` / `checkin` unless enable=False.
    """
    unknown = set(fields) - set(TRACK_FIELDS)
    if unknown:
        raise ValueError(f"unknown field(s): {', '.join(sorted(unknown))}")
    clean = {k: v for k, v in fields.items() if v is not None and v != ""}
    guard({k: v for k, v in clean.items() if k != "credential_ref"})
    ref = clean.get("credential_ref")
    if ref is not None and looks_secret(str(ref)):
        raise SecretLeak("credential_ref must be a reference (vault item id or name), not the secret itself")
    if "account_status" in clean and clean["account_status"] not in ACCOUNT_STATUSES:
        raise ValueError(f"account_status must be one of {', '.join(ACCOUNT_STATUSES)}")
    if "balance" in clean:
        clean["balance"] = _num(clean["balance"])
        clean["as_of"] = clock.now().isoformat(timespec="seconds")
    ch = state.setdefault("channels", {}).setdefault(offer.id, {})
    ch.update(clean)
    ch.setdefault("account_status", "active")
    if clean.get("account_status") == "needs_user" and clean.get("note"):
        st.add_todo(state, offer.id, "human", clean["note"])
    elif clean.get("account_status") and clean["account_status"] != "needs_user":
        st.resolve_todo(state, offer.id, "human")
    if offer.category == "daily-checkin" and enable is not False:
        cfgmod.channel(cfg, offer.id)["enabled"] = True
    elif enable is False:
        cfgmod.channel(cfg, offer.id)["enabled"] = False
    return {"channel": offer.id, **ch}


def plan(
    cfg: dict[str, Any],
    state: dict[str, Any],
    offers: list[cat.Offer] | None = None,
    now: dt.datetime | None = None,
    any_time: bool = True,
) -> dict[str, Any]:
    """Today's work list for an agent: each enabled check-in channel, whether it is due, and how to do it."""
    from .. import adapters, paths

    offers = offers or cat.load()
    by_id = {o.id: o for o in offers}
    now = now or clock.now()
    items = []
    for cid in cfgmod.enabled_channels(cfg):
        o = by_id.get(cid)
        if o is None or o.category != "daily-checkin":
            continue
        d = scheduler.is_due(cid, o, cfg, state, now=now, any_time=any_time)
        ad = adapters.get(o)
        chs = state.get("channels", {}).get(cid, {})
        chk = o.data.get("checkin", {})
        sop = paths.sop_dir() / f"{cid}.md"
        items.append(
            {
                "id": cid,
                "name": o.name,
                "due": d.due,
                "reason": d.reason,
                "next_at": d.next_at.isoformat(timespec="minutes") if d.next_at else None,
                "url": chs.get("where") or getattr(ad, "checkin_url", "") or o.url,
                "cadence": chk.get("cadence", "daily"),
                "reset": chk.get("reset"),
                "cooldown_hours": chk.get("cooldown_hours"),
                "manual_click": chk.get("manual", True),
                "streak": chk.get("streak", False),
                "tos": o.tos,
                "human_only": o.tos == "forbidden",
                "account": chs.get("account"),
                "credential_ref": chs.get("credential_ref"),
                "last_ok": chs.get("last_ok"),
                "balance": chs.get("balance"),
                "unit": chs.get("unit"),
                "notes": o.data.get("notes", ""),
                "sop": str(sop) if sop.exists() else None,
                "record": f"freeall record {cid} --status ok|already|failed|needs_user --balance N --gained N --note ...",
            }
        )
    items.sort(key=lambda x: (not x["due"], x["name"]))
    return {
        "date": now.date().isoformat(),
        "now": now.isoformat(timespec="minutes"),
        "timezone": clock.tz_name(),
        "due": [i["id"] for i in items if i["due"]],
        "channels": items,
        "rules": [
            "One person, one account: use only the account listed.",
            "Never solve captchas, KYC, phone or card steps for the user: record --status needs_user with a note.",
            "human_only channels (tos: forbidden): remind the user; record what they report.",
            "Channels whose sign-up is not signed_up are not due; see `freeall onboard next`.",
            "Never pass secret values to FreeAll.",
        ],
    }


def import_payload(state: dict[str, Any], cfg: dict[str, Any], payload: dict[str, Any] | list) -> dict[str, Any]:
    """Apply {"accounts": [{id, ...track fields}], "results": [{id, status, ...record fields}]} in one go.

    A bare list is treated as results. Every row is validated before anything is written.
    """
    if isinstance(payload, list):
        payload = {"results": payload}
    offers = {o.id: o for o in cat.load()}
    accounts, results = payload.get("accounts") or [], payload.get("results") or []
    errors = []
    for i, row in enumerate(accounts):
        if row.get("id") not in offers:
            errors.append(f"accounts[{i}]: unknown offer id {row.get('id')!r} (add it to your local catalog)")
    for i, row in enumerate(results):
        if row.get("id") not in offers:
            errors.append(f"results[{i}]: unknown offer id {row.get('id')!r}")
        if "status" not in row:
            errors.append(f"results[{i}]: status is required")
    if errors:
        raise ValueError("; ".join(errors))
    import copy

    work, wcfg = copy.deepcopy(state), copy.deepcopy(cfg)
    tracked, recorded = [], []
    for row in accounts:
        row = dict(row)
        oid = row.pop("id")
        enable = row.pop("enabled", None)
        tracked.append(track(work, wcfg, offers[oid], enable=enable, **row)["channel"])
    for row in results:
        row = dict(row)
        oid = row.pop("id")
        recorded.append(record(work, offers[oid], **row))
    state.clear()
    state.update(work)
    cfg.clear()
    cfg.update(wcfg)
    return {"tracked": tracked, "recorded": recorded}
