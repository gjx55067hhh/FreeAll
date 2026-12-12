"""Daily HTML report: Today / My assets / To-do / Settings. One self-contained file, English + Chinese."""

from __future__ import annotations

import datetime as dt
import json
from collections import defaultdict
from pathlib import Path
from typing import Any

from jinja2 import Environment, FileSystemLoader, select_autoescape
from markupsafe import Markup, escape

from . import __version__, paths
from . import catalog as cat
from .core import config as cfgmod
from .core import scheduler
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


ACCOUNT_LABEL = {
    "active": ("Active", "有效"),
    "pending": ("Pending", "等待中"),
    "needs_user": ("Needs you", "需要你"),
    "blocked": ("Blocked", "受阻"),
    "expired": ("Expired", "已过期"),
    "closed": ("Closed", "已关闭"),
}


PENDING_LABEL = ("Not yet", "未完成")
MISSED_LABEL = ("Missed", "漏签")
#: a monthly (or other periodic) claim still open: not a miss until its period ends
PERIOD_LABEL = ("Due this month", "本月待领")
#: check-in reset descriptions from the catalog, in Chinese
RESET_ZH = {"24h rolling": "24 小时滚动", "1st of month": "每月 1 日", "00:00 UTC": "UTC 0 点"}
#: human steps (sign-up `steps`) in both languages, beyond the requirement labels
STEP_LABEL = {
    "phone": ("phone", "手机验证"),
    "card": ("card", "绑卡"),
    "id": ("ID check", "实名认证"),
    "captcha": ("captcha", "验证码"),
    "oauth": ("OAuth approval", "授权确认"),
    "login": ("sign-in", "登录"),
    "email-code": ("email code", "邮箱验证码"),
    "approval": ("approval", "确认"),
}
SIGNUP_LABEL = {
    "pending": ("Pending", "待注册"),
    "signed_up": ("Signed up", "已注册"),
    "failed": ("Failed", "失败"),
    "needs_human": ("Needs you", "需要你"),
    "skipped": ("Skipped", "已跳过"),
}
HISTORY_DAYS = 14

#: why a channel is still open today, in both languages (reasons come from scheduler.is_due)
REASON_ZH = {
    "due": ("Not checked in yet", "尚未签到"),
    "monthly claim": ("This month's claim not taken yet", "本月的领取还没做"),
    "cooldown elapsed": ("Claim is open again", "已可再次领取"),
    "reminder only (site forbids automation)": (
        "Claim it yourself (site forbids automation)",
        "需你手动领取（该站禁止自动化）",
    ),
}


def _reason(text: str) -> tuple[str, str]:
    if text in REASON_ZH:
        return REASON_ZH[text]
    if text.startswith("login expired"):
        return ("Login expired: sign in again", "登录已失效，请重新登录")
    return (text, text)


def _wbr(value: Any) -> Markup:
    """Escape, then allow line breaks after slashes so long 'A/B/C' lists wrap between words, not inside them."""
    return Markup(str(escape(value if value is not None else "")).replace("/", "/<wbr>"))


def _num(v: Any) -> str:
    if v is None:
        return "—"
    f = float(v)
    return f"{f:,.0f}" if f.is_integer() else f"{f:,.2f}"


def _env() -> Environment:
    env = Environment(loader=FileSystemLoader(str(paths.templates_dir())), autoescape=select_autoescape(["html", "j2"]))
    env.globals["ACCOUNT_LABEL"] = ACCOUNT_LABEL
    env.globals["SIGNUP_LABEL"] = SIGNUP_LABEL
    env.globals["GROUPS"] = cat.GROUPS
    env.globals["CADENCE_LABEL"] = cat.CADENCE_LABEL
    env.globals["REQUIREMENT_LABEL"] = cat.REQUIREMENT_LABEL
    env.filters["num"] = _num
    env.filters["wbr"] = _wbr
    return env


def end_of_day(date: str) -> dt.datetime | None:
    """The moment to render a past day's report at (23:59:59 on the user's clock); None for today."""
    from .core import clock

    day = dt.date.fromisoformat(date)
    now = clock.now()
    if day > now.date():
        raise ValueError(f"{date} is in the future")
    if day == now.date():
        return None
    return dt.datetime.combine(day, dt.time(23, 59, 59), tzinfo=now.tzinfo)


def _spark(points: list[tuple[dt.datetime, float]], w: int = 120, h: int = 32) -> str | None:
    """SVG polyline points for a balance series (None with fewer than 2 points)."""
    if len(points) < 2:
        return None
    xs = [p[0].timestamp() for p in points]
    ys = [p[1] for p in points]
    x0, x1 = min(xs), max(xs)
    y0, y1 = min(ys), max(ys)
    sx = (x1 - x0) or 1
    sy = (y1 - y0) or 1
    pad = 3
    out = []
    for x, y in zip(xs, ys, strict=True):
        px = pad + (x - x0) / sx * (w - 2 * pad)
        py = h - pad - ((y - y0) / sy * (h - 2 * pad) if y1 != y0 else (h - 2 * pad) / 2)
        out.append(f"{px:.1f},{py:.1f}")
    return " ".join(out)


def infer_gains(runs: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Copies of `runs` where a check-in that recorded a higher balance than the channel's previous one but no
    `gained` gets the difference as `gained`, flagged `gained_inferred` (e.g. a site that credits on login, so
    the agent records `already` and only the balance). Runs must be in time order. Recorded gains win."""
    last: dict[str, tuple[float, str | None]] = {}
    out: list[dict[str, Any]] = []
    for r in runs:
        r = dict(r)
        bal = r.get("balance")
        cid = r["channel"]
        if bal is not None:
            prev = last.get(cid)
            same_unit = prev is not None and (prev[1] is None or r.get("unit") is None or prev[1] == r.get("unit"))
            if (
                r.get("action") == "checkin"
                and not r.get("gained")
                and r.get("status") in {"ok", "already"}
                and prev is not None
                and same_unit
                and float(bal) > prev[0]
            ):
                r["gained"] = round(float(bal) - prev[0], 2)
                r["gained_inferred"] = True
            last[cid] = (float(bal), r.get("unit") or (prev[1] if prev else None))
        out.append(r)
    return out


def _cadence(o: cat.Offer | None) -> str:
    return str((o.data.get("checkin", {}) if o else {}).get("cadence") or "daily")


PERIODIC = frozenset({"monthly", "weekly"})


def _periodic(o: cat.Offer | None) -> bool:
    """A claim that is open for a whole period (month/week), not a daily (or 24 h cooldown) check-in."""
    return _cadence(o) in PERIODIC


def _period_ended(day: dt.date, cadence: str) -> bool:
    """Is `day` the last day of its claim period (so an unclaimed periodic reward was missed)?"""
    if cadence == "monthly":
        return (day + dt.timedelta(days=1)).month != day.month
    if cadence == "weekly":
        return day.weekday() == 6
    return True


def build_context(
    cfg: dict[str, Any],
    state: dict[str, Any],
    offers: list[cat.Offer] | None = None,
    today: dt.date | None = None,
    now: dt.datetime | None = None,
    generated: dt.datetime | None = None,
) -> dict[str, Any]:
    """Everything the report shows, as plain data. `now` picks the day (a past day renders as of 23:59:59);
    `generated` is the time printed in the footer (default: the real clock)."""
    from .core import clock, onboarding

    offers = offers or cat.load()
    by_id = {o.id: o for o in offers}
    now = now or st.now()
    today = today or now.date()
    prof = cfg["profile"]
    elig = cat.eligible(offers, prof.get("region"), prof.get("accept", []), prof.get("min_tier", "B"), today)
    enabled = set(cfgmod.enabled_channels(cfg))
    zone = now.tzinfo

    def local(ts: str) -> dt.datetime:
        d = dt.datetime.fromisoformat(ts)
        return d.astimezone(zone) if d.tzinfo else d

    # only what had happened by `now` counts (matters when rendering a past day)
    all_runs = [r for r in state.get("runs", []) if r["channel"] in by_id and local(r["ts"]) <= now]
    all_runs.sort(key=lambda r: local(r["ts"]))
    all_runs = infer_gains(all_runs)

    # ---- Today
    runs = [r for r in all_runs if local(r["ts"]).date() == today]
    latest: dict[str, dict] = {}
    for r in runs:
        if r["action"] == "checkin" and r.get("status") != "skipped":
            latest[r["channel"]] = r
    today_rows: list[dict[str, Any]] = []
    gains_today: dict[str, float] = defaultdict(float)
    inferred_today: set[str] = set()
    for r in runs:  # every gain recorded today counts (a second claim the same day adds to the first)
        if r["action"] == "checkin" and r.get("gained"):
            gains_today[r["channel"]] += float(r["gained"])
            if r.get("gained_inferred"):
                inferred_today.add(r["channel"])
    for cid, r in latest.items():
        o = by_id[cid]
        today_rows.append(
            {
                "id": cid,
                "name": o.name,
                "group": o.group,
                "url": state.get("channels", {}).get(cid, {}).get("where") or o.url,
                "status": r["status"],
                "label": STATUS_LABEL.get(r["status"], (r["status"], r["status"])),
                "gained": r.get("gained"),
                "gained_inferred": bool(r.get("gained_inferred")),
                "periodic": _periodic(o),
                "balance": r.get("balance"),
                "unit": r.get("unit"),
                "streak": r.get("streak"),
                "message": r.get("message", ""),
                "via": r.get("via"),
                "time": local(r["ts"]).strftime("%H:%M"),
            }
        )
    # a channel counts toward today's total if it ran today or is still due today (a monthly claim already
    # taken this month, or a cooldown that opens tomorrow, is not part of today's work)
    # A monthly claim is open all month: until its period ends it is "due this month", not part of today's
    # ratio and never a daily miss.
    is_past = today < (generated or clock.now()).date()
    ran = {r["id"] for r in today_rows}
    for c in sorted(enabled):
        if c in by_id and by_id[c].category == "daily-checkin" and c not in ran:
            due = scheduler.is_due(c, by_id[c], cfg, state, now=now, any_time=True)
            if due.due or due.reason.startswith("login expired"):
                cadence = _cadence(by_id[c])
                periodic = cadence in PERIODIC and due.reason == "monthly claim"
                if periodic and not (is_past and _period_ended(today, cadence)):
                    row_st, label = "period", PERIOD_LABEL
                else:
                    row_st, label = ("missed", MISSED_LABEL) if is_past else ("pending", PENDING_LABEL)
                today_rows.append(
                    {
                        "id": c,
                        "name": by_id[c].name,
                        "group": by_id[c].group,
                        "url": state.get("channels", {}).get(c, {}).get("where") or by_id[c].url,
                        "status": row_st,
                        "label": label,
                        "periodic": row_st == "period",
                        "gained": None,
                        "gained_inferred": False,
                        "balance": None,
                        "unit": None,
                        "streak": None,
                        "via": None,
                        "message": _reason(due.reason)[0],
                        "message_zh": _reason(due.reason)[1],
                        "time": "",
                    }
                )
    order = {
        "failed": 0,
        "login_expired": 1,
        "needs_human": 2,
        "reminder": 3,
        "missed": 4,
        "pending": 4,
        "ok": 5,
        "already": 6,
        "period": 7,
    }
    today_rows.sort(key=lambda x: (order.get(x["status"], 9), x["name"]))
    streaks = [(r.get("streak") or 0, r["name"]) for r in today_rows]
    best = max(streaks, default=(0, None))
    # today's ratio counts only what was due that day: periodic claims (done or open) are reported apart
    daily_rows = [r for r in today_rows if not r.get("periodic")]
    todays = {r["id"] for r in daily_rows}
    summary: dict[str, Any] = {
        "ok": sum(1 for r in daily_rows if r["status"] in {"ok", "already"}),
        "total": len(todays),
        "period_open": sorted(r["name"] for r in today_rows if r["status"] == "period"),
        "period_done": sorted(r["name"] for r in today_rows if r.get("periodic") and r["status"] in {"ok", "already"}),
        "pending": sorted(r["name"] for r in today_rows if r["status"] == "pending"),
        "missed": sorted(r["name"] for r in today_rows if r["status"] == "missed"),
        "failed": sum(1 for r in today_rows if r["status"] in {"failed", "login_expired"}),
        "human": sum(1 for r in today_rows if r["status"] in {"needs_human", "reminder"}),
        **_gains(gains_today, latest, by_id, inferred_today),
        "best_streak": best[0],
        "best_streak_name": best[1] if best[0] else None,
    }

    # ---- balance history per channel (sparklines)
    series: dict[str, list[tuple[dt.datetime, float]]] = defaultdict(list)
    cut = now - dt.timedelta(days=30)
    for r in all_runs:
        if r.get("balance") is not None and local(r["ts"]) >= cut:
            series[r["channel"]].append((local(r["ts"]), float(r["balance"])))

    # ---- Holdings
    assets = []
    for cid in sorted(set(enabled) | set(state.get("channels", {}))):
        if cid not in by_id:
            continue
        o, chs = by_id[cid], state.get("channels", {}).get(cid, {})
        signup = onboarding.status_of(state, cid)
        if signup in {"pending", "failed", "skipped"} and not chs:
            continue  # enabled but never signed up: it's in the onboarding section, not a holding
        as_of = chs.get("as_of") or chs.get("last_ok")
        status = chs.get("account_status") or ("active" if cid in enabled else None)
        if signup == "needs_human":
            status = "needs_user"
        ends = _as_date(chs.get("expires") or o.expires)
        if ends is not None and ends < today and status in {None, "active", "pending"}:
            status = "expired"  # past its end date: shown as expired until you update or drop it
        exp_raw = chs.get("expires") or o.expires
        assets.append(
            {
                **o.summary(),
                "url": chs.get("where") or o.url,
                "account": chs.get("account"),
                "account_status": status or "active",
                "note": chs.get("note"),
                "as_of": local(as_of).strftime("%m-%d %H:%M") if as_of else None,
                "balance": chs.get("balance"),
                "unit": chs.get("unit"),
                "streak": chs.get("streak"),
                "expires": exp_raw,
                "expires_date": ends.isoformat() if ends else None,
                "days_left": (ends - today).days if ends else None,
                "login_expired": bool(chs.get("login_expired")),
                "spark": _spark(series.get(cid, [])),
                "spark_flat": len({v for _, v in series.get(cid, [])}) == 1,
                "spark_n": len(series.get(cid, [])),
                "last_ok": local(chs["last_ok"]).strftime("%m-%d %H:%M") if chs.get("last_ok") else None,
            }
        )
    status_order = {"active": 0, "pending": 1, "needs_user": 2, "blocked": 3, "expired": 4, "closed": 5}
    assets.sort(
        key=lambda a: (
            list(cat.GROUPS).index(a["group"]),
            status_order.get(a["account_status"], 9),
            cat.TIER_ORDER[a["tier"]],
            a["name"],
        )
    )
    live = [a for a in assets if a["account_status"] == "active"]  # only what you can use today counts
    summary["holdings"] = len(live)
    summary["value_monthly"] = round(sum(by_id[a["id"]].value_monthly for a in live), 2)
    summary["value_once"] = round(sum(by_id[a["id"]].value_once for a in live), 2)
    summary["value_estimate"] = any((by_id[a["id"]].data.get("value_usd") or {}).get("estimate") for a in live)
    groups = []
    for g, (en, zh, intro_en, intro_zh) in cat.GROUPS.items():
        items = [a for a in assets if a["group"] == g]
        if items:
            groups.append(
                {
                    "id": g,
                    "label": (en, zh),
                    "intro": (intro_en, intro_zh),
                    "items": items,
                    "value_monthly": sum(by_id[a["id"]].value_monthly for a in items if a in live),
                    "value_once": sum(by_id[a["id"]].value_once for a in items if a in live),
                }
            )
    # backwards-compatible grouping by category (used by older templates / agents)
    asset_groups = [
        {"category": c, "label": cat.CATEGORY_LABEL[c], "items": [a for a in assets if a["category"] == c]}
        for c in cat.CATEGORIES
    ]
    asset_groups = [g for g in asset_groups if g["items"]]

    # ---- What you hold that runs out soon (use it before it is gone)
    use_soon = []
    for a in assets:
        if a["account_status"] in {"expired", "closed"}:
            continue
        if a["days_left"] is not None and 0 <= a["days_left"] <= 21:
            use_soon.append({**a, "days": a["days_left"], "expires": a["expires_date"]})
    use_soon.sort(key=lambda x: x["days"])

    # ---- Onboarding
    elig_ids = {o.id for o in elig}
    q = onboarding.queue(state, offers, elig_ids, now=now)
    onboard = {
        "counts": q["counts"],
        "total": q["total"],
        "done": q["done"],
        "pct": round(100 * q["done"] / q["total"]) if q["total"] else 0,
        "next": q["next"],
        "failed": [i for i in q["items"] if i["status"] == "failed"],
        "waiting": [i for i in q["items"] if i["status"] == "needs_human"],
        "pending": [i for i in q["items"] if i["status"] == "pending"][:4],
        "skipped": [i for i in q["items"] if i["status"] == "skipped"],
    }
    signup_state = {i["id"]: i["status"] for i in q["items"]}

    # ---- Needs you
    human = [
        t | {"name": by_id[t["channel"]].name if t["channel"] in by_id else t["channel"]}
        for t in state.get("todos", [])
        if not t.get("done")
    ]
    needs: list[dict[str, Any]] = []
    seen: set[tuple[str, str]] = set()

    def need(cid: str, kind: str, text: str, text_zh: str | None = None) -> None:
        if (cid, kind) in seen:
            return
        seen.add((cid, kind))
        o = by_id.get(cid)
        needs.append(
            {
                "id": cid,
                "name": o.name if o else cid,
                "kind": kind,
                "text": text,
                "text_zh": text_zh or text,
                "url": (state.get("channels", {}).get(cid, {}).get("where") or (o.url if o else None)),
            }
        )

    for r in today_rows:
        if r["status"] in {"failed", "login_expired", "needs_human", "reminder"}:
            need(r["id"], r["status"], r.get("message") or r["label"][0], r.get("message") or r["label"][1])
    for t in human:
        kind = {"login": "login_expired", "signup": "needs_human"}.get(t["kind"], "needs_human")
        if (t["channel"], "login_expired") in seen or (t["channel"], "needs_human") in seen:
            continue
        need(t["channel"], kind, *_todo_text(t["text"], t["channel"]))
    for i in onboard["waiting"]:
        steps = i["steps"] or ["approval"]
        if i.get("reason"):
            need(i["id"], "needs_human", i["reason"])
        else:
            need(
                i["id"],
                "needs_human",
                "Finish signing up: " + ", ".join(STEP_LABEL.get(x, (x, x))[0] for x in steps),
                "完成注册：" + "、".join(STEP_LABEL.get(x, (x, x))[1] for x in steps),
            )
    for a in use_soon:
        if a["days"] <= 1:
            need(a["id"], "use_soon", f"Ends {a['expires']}: use it first", f"{a['expires']} 到期，抓紧用掉")
    attention = {n["id"] for n in needs if n["kind"] != "use_soon"}
    summary["attention"] = len(attention)
    summary["needs"] = len(needs)

    # ---- Discover: high-value offers you don't hold yet
    claimed = {cid for cid, s in signup_state.items() if s in {"signed_up", "needs_human", "skipped"}}
    claimed |= set(state.get("channels", {}))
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
        if _ends_within(o.days_left(today), 21) and o.id not in claimed
    ]
    expiring.sort(key=lambda x: x["days"])
    fresh_cut = today - dt.timedelta(days=14)
    soon = {e["id"] for e in expiring}
    new = [
        o.summary()
        for o in elig
        if o.id not in claimed and o.id not in soon and dt.date.fromisoformat(o.verified) >= fresh_cut
    ]
    new.sort(key=lambda x: (cat.TIER_ORDER[x["tier"]], x["name"]))

    def worth(o: cat.Offer) -> float:
        return o.value_monthly * 12 + o.value_once

    discover = [
        {**o.summary(), "days_left": o.days_left(today), "signup": signup_state.get(o.id, "pending")}
        for o in sorted(elig, key=lambda o: (cat.TIER_ORDER[o.tier], -worth(o), o.name))
        if o.id not in claimed and not o.local
    ]

    # ---- History (last 14 days)
    days: list[dict[str, Any]] = []
    for k in range(HISTORY_DAYS - 1, -1, -1):
        day = today - dt.timedelta(days=k)
        drs: dict[str, dict] = {}
        for r in all_runs:
            if (
                r["action"] == "checkin"
                and r.get("status") != "skipped"
                and local(r["ts"]).date() == day
                and not _periodic(by_id[r["channel"]])
            ):
                drs[r["channel"]] = r
        ok = sum(1 for r in drs.values() if r["status"] in {"ok", "already"})
        bad = sum(1 for r in drs.values() if r["status"] in {"failed", "login_expired"})
        other = len(drs) - ok - bad
        if day == today:  # same reading as the hero: everything due today, still-open channels included
            other += summary["total"] - len(drs) if summary["total"] > len(drs) else 0
        days.append(
            {
                "date": day.isoformat(),
                "label": day.strftime("%m-%d"),
                "dow": day.weekday(),
                "ok": ok,
                "failed": bad,
                "other": other,
                "total": ok + bad + other,
            }
        )
    peak = max((row["total"] for row in days), default=0) or 1
    for row in days:
        row["h_ok"] = round(row["ok"] / peak * 100, 1)
        row["h_failed"] = round(row["failed"] / peak * 100, 1)
        row["h_other"] = round(row["other"] / peak * 100, 1)
    recorded = [d for d in days if d["total"]]
    first_day = today - dt.timedelta(days=HISTORY_DAYS - 1)
    gains: dict[str, float] = defaultdict(float)
    last_run: dict[str, dict] = {}
    inferred14: set[str] = set()
    for r in all_runs:
        if r["action"] == "checkin" and r.get("gained") and local(r["ts"]).date() >= first_day:
            gains[r["channel"]] += float(r["gained"])
            last_run[r["channel"]] = r
            if r.get("gained_inferred"):
                inferred14.add(r["channel"])
    g14 = _gains(gains, last_run, by_id, inferred14)

    # ---- per-channel timeline: one dot per channel per day (what happened), with the 14-day gain per row
    tl_ids = [r["id"] for r in today_rows]
    for r in all_runs:
        if r["action"] == "checkin" and local(r["ts"]).date() >= first_day and r["channel"] not in tl_ids:
            tl_ids.append(r["channel"])
    g14_by = {g["id"]: g for g in g14["gained"]}
    today_status = {r["id"]: r["status"] for r in today_rows}
    timeline = []
    for cid in tl_ids:
        cells = []
        for dd in days:
            day = dt.date.fromisoformat(dd["date"])
            last_r = None
            gained_day = 0.0
            for r in all_runs:
                if (
                    r["channel"] == cid
                    and r["action"] == "checkin"
                    and r.get("status") != "skipped"
                    and local(r["ts"]).date() == day
                ):
                    last_r = r
                    gained_day += float(r.get("gained") or 0)
            cell_st: str | None = last_r["status"] if last_r else None
            if day == today and cid in today_status:
                cell_st = today_status[cid]
            cells.append(
                {
                    "date": dd["date"],
                    "status": cell_st,
                    "gained": gained_day or None,
                    "label": STATUS_LABEL.get(cell_st, (cell_st, cell_st)) if cell_st else None,
                }
            )
        timeline.append(
            {
                "id": cid,
                "name": by_id[cid].name,
                "periodic": _periodic(by_id[cid]),
                "cells": cells,
                "gain": g14_by.get(cid),
            }
        )
    tracked_from = next(
        (k for k, d in enumerate(days) if d["total"] or any(row["cells"][k]["status"] for row in timeline)), None
    )
    first_idx = next((k for k, d in enumerate(days) if d["total"]), None)
    history = {
        "days": days,
        "shown": days[first_idx:] if first_idx is not None else [],  # the chart starts at the first record
        "recorded": len(recorded),
        "ok": sum(d["ok"] for d in days),
        "failed": sum(d["failed"] for d in days),
        "expected": sum(d["total"] for d in days),
        "rate": round(100 * sum(d["ok"] for d in days) / max(1, sum(d["total"] for d in days))),
        "first": recorded[0]["date"] if recorded else None,
        "gained": g14["gained"],
        "gained_usd": g14["gained_usd"],
        "gained_usd_complete": g14["gained_usd_complete"],
        "timeline": timeline,
        "tracked_from": tracked_from,  # index into `days` of the first day with any record
    }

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
                "reset_zh": RESET_ZH.get(
                    o.data.get("checkin", {}).get("reset", ""), o.data.get("checkin", {}).get("reset", "")
                ),
            }
        )

    return {
        "version": __version__,
        "generated": (generated or clock.now()).strftime("%Y-%m-%d %H:%M"),
        "today": today.isoformat(),
        "weekday": today.weekday(),
        "is_past": is_past,
        "summary": summary,
        "today_rows": today_rows,
        "assets": assets,
        "groups": groups,
        "asset_groups": asset_groups,
        "use_soon": use_soon,
        "expiring": expiring,
        "human": human,
        "needs": needs,
        "onboard": onboard,
        "history": history,
        "discover": discover,
        "new": new[:8],
        "settings": settings,
        "schedule": {"time": cfg["schedule"]["time"], "installed": cfg["schedule"].get("installed")},
        "catalog_count": len([o for o in offers if not o.is_expired(today)]),
        "eligible_count": len(elig),
        "lang": None,  # default page language (en / zh); None = follow the browser
        "serve": None,  # filled by `freeall serve`: {"token": ..., "endpoint": ...}
    }


def _gains(
    amounts: dict[str, float],
    runs: dict[str, dict],
    by_id: dict[str, cat.Offer],
    inferred: set[str] | None = None,
) -> dict[str, Any]:
    """Gains per channel, never summed across channels (different sites' credits are different currencies).
    A USD equivalent is given per channel when the catalog states what one unit is worth, and as a total
    only over those channels (`gained_usd_complete` says whether every channel had a value)."""
    rows: list[dict[str, Any]] = []
    for cid, amount in amounts.items():
        if not amount:
            continue
        unit = (runs.get(cid) or {}).get("unit") or "credits"
        per = cat.usd_per_unit(by_id.get(cid), unit)
        rows.append(
            {
                "id": cid,
                "name": by_id[cid].name if cid in by_id else cid,
                "amount": amount,
                "unit": unit,
                "usd": round(amount * per, 2) if per is not None else None,
                "inferred": cid in (inferred or set()),  # read from the balance rise, not recorded as a gain
            }
        )
    rows.sort(key=lambda r: (-(r["usd"] or 0), -r["amount"], r["name"]))
    priced: list[float] = [float(r["usd"]) for r in rows if r["usd"] is not None]
    return {
        "gained": rows,
        "gained_usd": round(sum(priced), 2) if priced else None,
        "gained_usd_complete": bool(rows) and len(priced) == len(rows),
    }


def _todo_text(text: str, cid: str) -> tuple[str, str]:
    """English + Chinese for to-do texts FreeAll itself writes; anything else is the user's own words."""
    if text.startswith("Session expired"):
        return text, f"登录已失效：运行 `freeall login {cid}` 重新登录"
    if text.startswith("Finish signing up: "):
        steps = [x.strip() for x in text.split(":", 1)[1].split(",") if x.strip()]
        return text, "完成注册：" + "、".join(STEP_LABEL.get(x, (x, x))[1] for x in steps)
    if text == "Needs a human step":
        return text, "需要你本人操作一步"
    return text, text


def _ends_within(days: int | None, limit: int) -> bool:
    return days is not None and 0 <= days <= limit


def _as_date(v: Any) -> dt.date | None:
    if isinstance(v, dt.date):
        return v
    if not isinstance(v, str) or len(v) < 10:
        return None
    try:
        return dt.date.fromisoformat(v[:10])
    except ValueError:
        return None


def render(context: dict[str, Any]) -> str:
    tpl = _env().get_template("report.html.j2")
    return tpl.render(
        **context,
        context_json=json.dumps(
            {
                "settings": context["settings"],
                "time": context["schedule"]["time"],
                "serve": context["serve"],
                "lang": context.get("lang"),
            },
            ensure_ascii=False,
        ),
    )


def write(context: dict[str, Any], out: Path | None = None) -> Path:
    """Write the report. `out` may be a file, or a directory that gets report-<date>.html plus latest.html.
    Default: FREEALL_HOME/reports/."""
    dated = out is None or out.is_dir() or out.suffix == ""
    if out is None or dated:
        out = (out or paths.home() / "reports") / f"report-{context['today']}.html"
    out.parent.mkdir(parents=True, exist_ok=True)
    html = render(context)
    out.write_text(html, encoding="utf-8")
    if dated:
        (out.parent / "latest.html").write_text(html, encoding="utf-8")
    return out


def screenshot(html: Path, png: Path, width: int = 1440) -> Path:
    """Full-page PNG of a report (needs the optional Playwright extra). Animations are off for the capture."""
    try:
        from playwright.sync_api import sync_playwright
    except ImportError as e:
        raise RuntimeError("PNG needs Playwright: pip install 'freeall[browser]' && playwright install chromium") from e
    png.parent.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as p:
        b = p.chromium.launch()
        try:
            mobile = width < 700
            pg = b.new_page(
                viewport={"width": width, "height": 844 if mobile else 900},
                device_scale_factor=2 if mobile else 1.5,
                is_mobile=mobile,
                has_touch=mobile,
                reduced_motion="reduce",
            )
            pg.goto(html.resolve().as_uri())
            pg.wait_for_timeout(300)
            pg.screenshot(path=str(png), full_page=True)
        finally:
            b.close()
    return png


# ---------------- demo data (fake, for report/sample.html and screenshots) ----------------

DEMO_NOW = dt.datetime(2026, 12, 12, 9, 12, tzinfo=dt.timezone(dt.timedelta(hours=8)))


def demo(now: dt.datetime | None = None) -> tuple[dict[str, Any], dict[str, Any]]:
    """Fake config + state with two weeks of history. No real account data."""
    now = now or DEMO_NOW
    cfg = json.loads(json.dumps(cfgmod.DEFAULTS))
    cfg["timezone"] = None
    cfg["profile"].update(
        {"emails": ["demo@example.com"], "region": "JP", "accept": ["email", "github", "google", "phone"]}
    )
    cfg["agent"] = {"name": "claude-code", "browser": "agent"}
    cfg["schedule"]["installed"] = "agent"
    for cid, tm in {
        "pixai": None,
        "genspark": None,
        "pixverse": None,
        "dreamina": "14:10",
        "altare": None,
        "kling": None,
    }.items():
        cfg["channels"][cid] = {"enabled": True, **({"time": tm} if tm else {})}
    acct = "demo@example.com"
    runs: list[dict[str, Any]] = []
    bal = {"pixai": 0.0, "genspark": 0.0, "pixverse": 0.0, "altare": 20.0, "dreamina": 0.0}
    for k in range(13, 0, -1):  # thirteen days of history before today
        day = now - dt.timedelta(days=k)
        at = day.replace(hour=9, minute=11).isoformat(timespec="seconds")
        streak = 14 - k
        bal["pixai"] += 10000
        runs.append(
            {
                "ts": at,
                "channel": "pixai",
                "action": "checkin",
                "status": "ok",
                "gained": 10000,
                "balance": bal["pixai"],
                "unit": "credits",
                "streak": streak,
            }
        )
        if k == 5:
            runs.append(
                {
                    "ts": at,
                    "channel": "genspark",
                    "action": "checkin",
                    "status": "failed",
                    "message": "Daily Gift not granted yet",
                }
            )
        else:
            bal["genspark"] = 100.0 if k % 3 else 200.0
            runs.append(
                {
                    "ts": at,
                    "channel": "genspark",
                    "action": "checkin",
                    "status": "ok",
                    "gained": 100,
                    "balance": bal["genspark"],
                    "unit": "credits",
                }
            )
        if k == 9:
            runs.append(
                {
                    "ts": at,
                    "channel": "pixverse",
                    "action": "checkin",
                    "status": "login_expired",
                    "message": "Session expired",
                }
            )
        else:
            bal["pixverse"] = 30.0 + (k % 4) * 30
            runs.append(
                {
                    "ts": at,
                    "channel": "pixverse",
                    "action": "checkin",
                    "status": "already",
                    "balance": bal["pixverse"],
                    "unit": "credits",
                }
            )
        bal["altare"] += 13.33 + 0.67 * min(streak, 10)
        runs.append(
            {
                "ts": at,
                "channel": "altare",
                "action": "checkin",
                "status": "ok",
                "via": "human",
                "gained": round(13.33 + 0.67 * min(streak, 10), 2),
                "balance": round(bal["altare"], 2),
                "unit": "Bolts",
                "streak": streak,
            }
        )
        if k % 2:
            bal["dreamina"] += 60
            runs.append(
                {
                    "ts": day.replace(hour=14, minute=12).isoformat(timespec="seconds"),
                    "channel": "dreamina",
                    "action": "checkin",
                    "status": "ok",
                    "gained": 60,
                    "balance": bal["dreamina"],
                    "unit": "credits",
                }
            )
    ts = now.isoformat(timespec="seconds")
    y = (now - dt.timedelta(days=1)).isoformat(timespec="seconds")
    runs += [
        {
            "ts": ts,
            "channel": "pixai",
            "action": "checkin",
            "status": "ok",
            "gained": 18000,
            "balance": bal["pixai"] + 18000,
            "unit": "credits",
            "streak": 14,
            "message": "Daily 10,000 + 7-day bonus",
        },
        {
            "ts": ts,
            "channel": "genspark",
            "action": "checkin",
            "status": "ok",
            "gained": 100,
            "balance": 300,
            "unit": "credits",
            "message": "Daily Gift (granted on login)",
        },
        {
            "ts": ts,
            "channel": "pixverse",
            "action": "checkin",
            "status": "already",
            "balance": 60,
            "unit": "credits",
            "message": "Daily login already claimed",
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
            "message": "Session expired: sign in again",
        },
    ]
    day_iso = (now + dt.timedelta(days=10)).date().isoformat()
    held: dict[str, dict[str, Any]] = {
        "pixai": {"balance": bal["pixai"] + 18000, "unit": "credits", "streak": 14, "last_ok": ts},
        "genspark": {"balance": 300, "unit": "credits", "last_ok": ts, "note": "Daily gift expires 24 h after grant"},
        "pixverse": {"balance": 60, "unit": "credits", "last_ok": ts, "note": "Daily credits expire the same day"},
        "dreamina": {
            "balance": bal["dreamina"],
            "unit": "credits",
            "last_ok": y,
            "next_eligible": (now + dt.timedelta(hours=5)).isoformat(timespec="minutes"),
        },
        "altare": {"balance": round(bal["altare"], 2), "unit": "Bolts", "streak": 13, "last_ok": y},
        "kling": {"login_expired": ts},
        "openrouter-free": {"balance": 50, "unit": "free req/day", "where": "https://openrouter.ai/keys"},
        "github-copilot-free": {"balance": 2000, "unit": "completions/mo"},
        "gemini-api-free": {"note": "Flash-Lite and Gemma volume on the free tier"},
        "cloudflare-workers-ai": {"balance": 10000, "unit": "Neurons/day"},
        "deepgram-200": {"balance": 200, "unit": "USD", "expires": day_iso, "note": "Use the credit before it lapses"},
        "jetbrains-noncommercial": {"note": "Non-commercial licence, renews yearly"},
        "elevenlabs-free": {"balance": 10000, "unit": "chars/mo"},
        "manus-free": {"balance": 300, "unit": "credits/day"},
    }
    channels = {cid: {"account": acct, "account_status": "active", **v} for cid, v in held.items()}
    for cid in ("pixai", "pixverse", "genspark", "altare", "dreamina", "openrouter-free", "deepgram-200"):
        channels[cid]["as_of"] = channels[cid].get("last_ok", ts)
    state = {
        "runs": runs,
        "channels": channels,
        "todos": [
            {"channel": "kling", "kind": "login", "text": "Session expired: sign in to Kling again", "since": ts},
        ],
        "signups": {
            "voyage-ai-tokens": {
                "status": "failed",
                "reason": "Verification email never arrived",
                "attempts": 1,
                "updated": y,
                "next_retry": (now + dt.timedelta(hours=14)).isoformat("T", "minutes"),
            },
            "kaggle-gpu": {
                "status": "needs_human",
                "steps": ["phone"],
                "updated": y,
                "reason": "Verify your phone number in Kaggle settings to unlock GPUs",
            },
            "runway-welcome": {"status": "skipped", "updated": y},
        },
    }
    return cfg, state
