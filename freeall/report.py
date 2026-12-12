"""Daily HTML report: Today / My assets / To-do / Settings. One self-contained file, English + Chinese."""

from __future__ import annotations

import datetime as dt
import json
from collections import defaultdict
from pathlib import Path
from typing import Any

from jinja2 import Environment, FileSystemLoader, select_autoescape

from . import __version__, paths
from . import catalog as cat
from .core import config as cfgmod
from .core import state as st

STATUS_LABEL = {
    "ok": ("Checked in", "已签到"),
    "already": ("Already done", "今日已领"),
    "failed": ("Failed", "失败"),
    "login_expired": ("Login expired", "登录失效"),
    "needs_human": ("Needs you", "需要你"),
    "reminder": ("Do it by hand", "需手动"),
    "skipped": ("Skipped", "跳过"),
    "not_supported": ("N/A", "不适用"),
}


def _env() -> Environment:
    env = Environment(loader=FileSystemLoader(str(paths.templates_dir())), autoescape=select_autoescape(["html", "j2"]))
    env.filters["num"] = lambda v: "—" if v is None else (f"{v:,.0f}" if float(v).is_integer() else f"{v:,.2f}")
    return env


def build_context(
    cfg: dict[str, Any],
    state: dict[str, Any],
    offers: list[cat.Offer] | None = None,
    today: dt.date | None = None,
    now: dt.datetime | None = None,
) -> dict[str, Any]:
    offers = offers or cat.load()
    by_id = {o.id: o for o in offers}
    now = now or st.now()
    today = today or now.date()
    prof = cfg["profile"]
    elig = cat.eligible(offers, prof.get("region"), prof.get("accept", []), prof.get("min_tier", "B"), today)
    enabled = set(cfgmod.enabled_channels(cfg))

    # ---- Today
    runs = [r for r in st.runs_on(state, today) if r["channel"] in by_id]
    latest: dict[str, dict] = {}
    for r in runs:
        if r["action"] == "checkin" and r.get("status") != "skipped":
            latest[r["channel"]] = r
    today_rows, gained = [], defaultdict(float)
    for cid, r in latest.items():
        o = by_id[cid]
        if r.get("gained"):
            gained[r.get("unit") or "credits"] += r["gained"]
        today_rows.append(
            {
                "id": cid,
                "name": o.name,
                "url": o.url,
                "status": r["status"],
                "label": STATUS_LABEL.get(r["status"], (r["status"], r["status"])),
                "gained": r.get("gained"),
                "unit": r.get("unit"),
                "streak": r.get("streak"),
                "message": r.get("message", ""),
                "time": r["ts"][11:16],
            }
        )
    order = {"failed": 0, "login_expired": 1, "needs_human": 2, "reminder": 3, "ok": 4, "already": 5}
    today_rows.sort(key=lambda x: (order.get(x["status"], 9), x["name"]))
    summary = {
        "ok": sum(1 for r in today_rows if r["status"] in {"ok", "already"}),
        "total": len([c for c in enabled if c in by_id and by_id[c].category == "daily-checkin"]),
        "failed": sum(1 for r in today_rows if r["status"] in {"failed", "login_expired"}),
        "human": sum(1 for r in today_rows if r["status"] in {"needs_human", "reminder"}),
        "gained": dict(gained),
        "best_streak": max([r["streak"] or 0 for r in today_rows] or [0]),
    }

    # ---- Assets
    assets = []
    for cid in sorted(set(enabled) | set(state.get("channels", {}))):
        if cid not in by_id:
            continue
        o, chs = by_id[cid], state.get("channels", {}).get(cid, {})
        assets.append(
            {
                "id": cid,
                "name": o.name,
                "what": o.what,
                "what_zh": o.what_zh,
                "url": o.url,
                "category": o.category,
                "tier": o.tier,
                "balance": chs.get("balance"),
                "unit": chs.get("unit"),
                "streak": chs.get("streak"),
                "expires": chs.get("expires") or o.expires,
                "value": o.value_label(),
                "login_expired": bool(chs.get("login_expired")),
                "offer": o.offer,
                "offer_zh": o.offer_zh,
            }
        )
    assets.sort(key=lambda a: (cat.CATEGORIES.index(a["category"]), cat.TIER_ORDER[a["tier"]], a["name"]))

    # ---- To-do
    claimed = set(state.get("channels", {})) | enabled
    expiring = [
        {
            "id": o.id,
            "name": o.name,
            "days": o.days_left(today),
            "expires": o.expires,
            "url": o.data.get("claim_url") or o.url,
            "offer": o.offer,
            "offer_zh": o.offer_zh,
            "tier": o.tier,
        }
        for o in elig
        if o.days_left(today) is not None and 0 <= o.days_left(today) <= 21 and o.id not in claimed
    ]
    expiring.sort(key=lambda x: x["days"])
    human = [
        t | {"name": by_id[t["channel"]].name if t["channel"] in by_id else t["channel"]}
        for t in state.get("todos", [])
        if not t.get("done")
    ]
    fresh_cut = today - dt.timedelta(days=14)
    soon = {e["id"] for e in expiring}
    new = [
        {
            "id": o.id,
            "name": o.name,
            "tier": o.tier,
            "offer": o.offer,
            "offer_zh": o.offer_zh,
            "value": o.value_label(),
            "url": o.data.get("claim_url") or o.url,
            "requirements": o.requirements,
        }
        for o in elig
        if o.id not in claimed and o.id not in soon and dt.date.fromisoformat(o.verified) >= fresh_cut
    ]
    new.sort(key=lambda x: (cat.TIER_ORDER[x["tier"]], x["name"]))

    # ---- Settings
    settings = []
    for o in offers:
        if o.category != "daily-checkin":
            continue
        ch = cfg.get("channels", {}).get(o.id, {})
        settings.append(
            {
                "id": o.id,
                "name": o.name,
                "enabled": bool(ch.get("enabled")),
                "time": ch.get("time") or "",
                "eligible": o in elig,
                "tos": o.tos,
                "cadence": o.data.get("checkin", {}).get("cadence"),
                "cooldown": o.data.get("checkin", {}).get("cooldown_hours"),
                "reset": o.data.get("checkin", {}).get("reset", ""),
            }
        )

    return {
        "version": __version__,
        "generated": now.strftime("%Y-%m-%d %H:%M"),
        "today": today.isoformat(),
        "summary": summary,
        "today_rows": today_rows,
        "assets": assets,
        "expiring": expiring,
        "human": human,
        "new": new[:8],
        "settings": settings,
        "schedule": {"time": cfg["schedule"]["time"], "installed": cfg["schedule"].get("installed")},
        "catalog_count": len([o for o in offers if not o.is_expired(today)]),
        "eligible_count": len(elig),
        "serve": None,  # filled by `freeall serve`: {"token": ..., "endpoint": ...}
    }


def render(context: dict[str, Any]) -> str:
    tpl = _env().get_template("report.html.j2")
    return tpl.render(
        **context,
        context_json=json.dumps(
            {"settings": context["settings"], "time": context["schedule"]["time"], "serve": context["serve"]},
            ensure_ascii=False,
        ),
    )


def write(context: dict[str, Any], out: Path | None = None) -> Path:
    out = out or (paths.home() / "reports" / f"report-{context['today']}.html")
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(render(context), encoding="utf-8")
    latest = out.parent / "latest.html"
    if out.name != "latest.html" and out.parent.name == "reports":
        latest.write_text(out.read_text(encoding="utf-8"), encoding="utf-8")
    return out


# ---------------- demo data (fake, for report/sample.html and screenshots) ----------------

DEMO_NOW = dt.datetime(2026, 12, 12, 9, 12, tzinfo=dt.timezone(dt.timedelta(hours=8)))


def demo(now: dt.datetime | None = None) -> tuple[dict[str, Any], dict[str, Any]]:
    """Fake config + state. No real account data."""
    now = now or DEMO_NOW
    cfg = json.loads(json.dumps(cfgmod.DEFAULTS))
    cfg["profile"].update(
        {"emails": ["demo@example.com"], "region": "JP", "accept": ["email", "github", "google", "phone"]}
    )
    for cid, t in {
        "pixai": None,
        "genspark": None,
        "pixverse": None,
        "dreamina": "14:10",
        "altare": None,
        "kling": None,
    }.items():
        cfg["channels"][cid] = {"enabled": True, **({"time": t} if t else {})}
    for cid in ("openrouter-free", "github-copilot-free", "cloudflare-workers-ai", "deepgram-200", "manus-free"):
        cfg["channels"][cid] = {"enabled": True}
    ts = now.isoformat(timespec="seconds")
    y = (now - dt.timedelta(days=1)).isoformat(timespec="seconds")
    runs = [
        {
            "ts": y,
            "channel": "pixai",
            "action": "checkin",
            "status": "ok",
            "gained": 15000,
            "balance": 15000,
            "unit": "credits",
            "streak": 1,
        },
        {
            "ts": ts,
            "channel": "pixai",
            "action": "checkin",
            "status": "ok",
            "gained": 18000,
            "balance": 33000,
            "unit": "credits",
            "streak": 2,
            "message": "claimed",
        },
        {
            "ts": ts,
            "channel": "genspark",
            "action": "checkin",
            "status": "ok",
            "gained": 100,
            "balance": 300,
            "unit": "credits",
            "message": "visited (auto-granted on login)",
        },
        {
            "ts": ts,
            "channel": "pixverse",
            "action": "checkin",
            "status": "already",
            "balance": 60,
            "unit": "credits",
            "message": "Daily Login already Claimed",
        },
        {
            "ts": ts,
            "channel": "dreamina",
            "action": "checkin",
            "status": "already",
            "balance": 120,
            "unit": "credits",
            "message": "cooldown: claimable at 2026-12-12T15:20+08:00",
        },
        {
            "ts": ts,
            "channel": "altare",
            "action": "checkin",
            "status": "reminder",
            "message": "Open the daily rewards page and press claim yourself (automation is not allowed).",
        },
        {
            "ts": ts,
            "channel": "kling",
            "action": "checkin",
            "status": "login_expired",
            "message": "Session expired: run `freeall login kling`",
        },
    ]
    state = {
        "runs": runs,
        "channels": {
            "pixai": {"balance": 33000, "unit": "credits", "streak": 2, "last_ok": ts},
            "genspark": {"balance": 300, "unit": "credits", "last_ok": ts, "expires": "24 h after grant"},
            "pixverse": {"balance": 60, "unit": "credits", "last_ok": ts, "expires": "end of day"},
            "dreamina": {"balance": 120, "unit": "credits", "next_eligible": "2026-12-12T15:20+08:00"},
            "altare": {"balance": 58.67, "unit": "Bolts", "streak": 3},
            "kling": {"login_expired": ts},
            "openrouter-free": {"balance": 50, "unit": "free req/day"},
            "github-copilot-free": {"balance": 2000, "unit": "completions/mo"},
            "cloudflare-workers-ai": {"balance": 10000, "unit": "Neurons/day"},
            "deepgram-200": {"balance": 200, "unit": "USD", "expires": None},
            "manus-free": {"balance": 300, "unit": "credits/day"},
        },
        "todos": [
            {"channel": "kling", "kind": "login", "text": "Session expired: run `freeall login kling`", "since": ts},
            {
                "channel": "e2b-100",
                "kind": "human",
                "text": "Add and verify your payment card to unlock the credit",
                "since": y,
            },
        ],
    }
    return cfg, state
