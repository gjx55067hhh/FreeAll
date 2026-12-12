import json
import re

from freeall import report


def test_demo_report_renders_all_sections(tmp_path):
    cfg, state = report.demo()
    ctx = report.build_context(cfg, state, now=report.DEMO_NOW)
    gained = {g["id"]: g for g in ctx["summary"]["gained"]}
    assert gained["pixai"]["amount"] == 18000 and gained["genspark"]["amount"] == 100  # per channel, never summed
    assert ctx["summary"]["gained_usd"] == round(gained["pixai"]["usd"] + gained["genspark"]["usd"], 2)
    assert ctx["summary"]["failed"] == 1  # kling login expired
    assert any(h["kind"] == "login" for h in ctx["human"])
    assert any(e["id"] == "muse-ember-free-week" for e in ctx["expiring"])
    html = report.render(ctx)
    for anchor in (
        'id="needs"',
        'id="today"',
        'id="holdings"',
        'id="history"',
        'id="onboarding"',
        'id="discover"',
        'id="settings"',
    ):
        assert anchor in html
    assert 'id="fa-logo"' in html and "PingFang SC" in html and "prefers-reduced-motion" in html
    assert "url(http" not in html and "@import" not in html
    assert 'class="zh"' in html and 'class="en"' in html
    assert "<script src" not in html and "<link " not in html  # single self-contained file
    data = json.loads(re.search(r'<script id="ctx" type="application/json">(.*?)</script>', html, re.S).group(1))
    assert data["serve"] is None  # static file carries no write token
    out = report.write(ctx, tmp_path / "r.html")
    assert out.read_text(encoding="utf-8") == html


def test_report_escapes_untrusted_messages():
    cfg, state = report.demo()
    state["runs"][-1]["message"] = "<script>alert(1)</script>"
    html = report.render(report.build_context(cfg, state, now=report.DEMO_NOW))
    assert "<script>alert(1)</script>" not in html


def test_empty_state_report():
    from freeall.core import config as cfgmod
    from freeall.core import state as st

    html = report.render(report.build_context(cfgmod.load(), st.load()))
    assert "freeall init" in html


def test_demo_report_has_every_section_filled():
    cfg, state = report.demo()
    ctx = report.build_context(cfg, state, now=report.DEMO_NOW, generated=report.DEMO_NOW)
    s = ctx["summary"]
    assert s["holdings"] >= 10 and s["value_monthly"] > 0 and s["best_streak"] == 14
    assert ctx["needs"] and ctx["use_soon"] and ctx["discover"] and ctx["groups"]
    assert ctx["history"]["recorded"] == 14 and ctx["history"]["failed"] >= 1
    assert all(len(d) for d in ctx["history"]["days"])
    counts = ctx["onboard"]["counts"]
    assert counts["failed"] == 1 and counts["needs_human"] == 1 and counts["skipped"] == 1 and counts["pending"] > 0
    assert any(a["spark"] for a in ctx["assets"])
    assert {r["status"] for r in ctx["today_rows"]} >= {"ok", "already", "login_expired", "reminder"}
    assert not ctx["is_past"] and ctx["generated"] == "2026-12-12 09:12"
    html = report.render(ctx)
    assert "Verification email never arrived" in html  # failed sign-up reason is shown
    assert html.count('<details class="h') == len(ctx["assets"])


def test_past_day_report_only_counts_what_had_happened(monkeypatch):
    import datetime as dt

    from freeall.core import clock

    cfg, state = report.demo()
    day = dt.datetime(2026, 12, 10, 23, 59, 59, tzinfo=report.DEMO_NOW.tzinfo)
    ctx = report.build_context(cfg, state, now=day)
    assert ctx["today"] == "2026-12-10" and ctx["is_past"]
    assert ctx["history"]["days"][-1]["date"] == "2026-12-10"
    assert all(r["time"] != "09:12" or r["status"] != "login_expired" for r in ctx["today_rows"])
    monkeypatch.setattr(clock, "now", lambda: dt.datetime(2026, 12, 13, 1, 0, tzinfo=report.DEMO_NOW.tzinfo))
    assert report.end_of_day("2026-12-12").hour == 23
    assert report.end_of_day("2026-12-13") is None
    import pytest

    with pytest.raises(ValueError):
        report.end_of_day("2026-12-14")


def test_group_and_cadence_on_every_offer():
    from freeall import catalog as cat

    for o in cat.load(local=False):
        s = o.summary()
        assert s["group"] in cat.GROUPS and s["cadence"] in cat.CADENCE_LABEL
        for k in ("offer", "value", "requirements", "region", "expires", "verified"):
            assert k in s


def _kling_state():
    import datetime as dt

    from freeall import catalog as cat
    from freeall.core import config as cfgmod

    tz = dt.timezone(dt.timedelta(hours=8))
    cfg = json.loads(json.dumps(cfgmod.DEFAULTS))
    cfg["timezone"] = None
    cfg["channels"] = {"pixai": {"enabled": True}, "pixverse": {"enabled": True}, "kling": {"enabled": True}}
    runs = [
        {
            "ts": "2026-12-11T09:00:00+08:00",
            "channel": "pixverse",
            "action": "checkin",
            "status": "already",
            "balance": 60,
            "unit": "credits",
        },
        {
            "ts": "2026-12-12T09:00:00+08:00",
            "channel": "pixverse",
            "action": "checkin",
            "status": "already",
            "balance": 90,
            "unit": "credits",
        },
        {
            "ts": "2026-12-12T09:00:00+08:00",
            "channel": "pixai",
            "action": "checkin",
            "status": "ok",
            "gained": 10000,
            "balance": 10000,
            "unit": "credits",
        },
    ]
    state = {
        "runs": runs,
        "channels": {c: {"account": "a@example.com"} for c in cfg["channels"]},
        "todos": [],
        "signups": {},
    }
    return cfg, state, cat, tz


def test_monthly_claim_is_not_a_daily_miss():
    import datetime as dt

    from freeall import report

    cfg, state, cat, tz = _kling_state()
    gen = dt.datetime(2026, 12, 13, 2, 0, tzinfo=tz)
    ctx = report.build_context(cfg, state, now=dt.datetime(2026, 12, 12, 23, 59, 59, tzinfo=tz), generated=gen)
    s = ctx["summary"]
    assert (s["ok"], s["total"]) == (2, 2) and s["missed"] == [] and s["period_open"] == ["Kling AI"]
    kling = next(r for r in ctx["today_rows"] if r["id"] == "kling")
    assert kling["status"] == "period" and kling["label"][1] == "本月待领"
    # on the last day of the month an unclaimed monthly reward is missed
    gen2 = dt.datetime(2027, 1, 1, 2, 0, tzinfo=tz)
    ctx2 = report.build_context(cfg, state, now=dt.datetime(2026, 12, 31, 23, 59, 59, tzinfo=tz), generated=gen2)
    assert "Kling AI" in ctx2["summary"]["missed"]
    html = report.render(ctx)
    assert "本月待领" in html


def test_gain_inferred_from_balance_rise():
    import datetime as dt

    from freeall import report

    cfg, state, cat, tz = _kling_state()
    ctx = report.build_context(
        cfg, state, now=dt.datetime(2026, 12, 12, 23, 59, 59, tzinfo=tz), generated=dt.datetime(2026, 12, 13, tzinfo=tz)
    )
    pv = next(g for g in ctx["summary"]["gained"] if g["id"] == "pixverse")
    assert pv["amount"] == 30 and pv["inferred"] is True
    assert any(g["id"] == "pixverse" and g["inferred"] for g in ctx["history"]["gained"])
    assert not next(g for g in ctx["summary"]["gained"] if g["id"] == "pixai")["inferred"]
    # recorded gains win, falls are not gains, first reading is not a gain
    out = report.infer_gains(
        [
            {"channel": "x", "action": "checkin", "status": "ok", "balance": 5},
            {"channel": "x", "action": "checkin", "status": "ok", "balance": 3},
            {"channel": "x", "action": "checkin", "status": "ok", "balance": 9, "gained": 2},
        ]
    )
    assert [r.get("gained") for r in out] == [None, None, 2] and not out[2].get("gained_inferred")


def test_ring_legend_and_trend_cells_complete():
    import datetime as dt
    import re

    from freeall import report

    cfg, state = report.demo()
    ctx = report.build_context(cfg, state, now=report.DEMO_NOW, generated=report.DEMO_NOW)
    html = report.render(ctx)
    cap = html.split('<div class="cap">', 1)[1].split("</div>", 1)[0]
    for st in {r["status"] for r in ctx["today_rows"]}:
        assert report.STATUS_LABEL.get(st, (st, st))[1] in cap or st in {"pending", "missed", "period"}
    assert len(re.findall(r"<span><i ", cap)) == len({r["status"] for r in ctx["today_rows"]})
    cells = re.findall(r'<div class="c-spark">(.*?)</div>', html)
    assert cells and all(c.strip() for c in cells)  # never a blank trend cell
    assert ctx["history"]["timeline"] and len(ctx["history"]["timeline"][0]["cells"]) == 14
    _ = dt
