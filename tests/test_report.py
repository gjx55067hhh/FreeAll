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
