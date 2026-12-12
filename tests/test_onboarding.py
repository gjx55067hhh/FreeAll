"""Sign-up states and how they carry forward into check-ins."""

import datetime as dt
import json

import pytest
from typer.testing import CliRunner

from freeall import catalog as cat
from freeall.cli import app
from freeall.core import config as cfgmod
from freeall.core import external as ext
from freeall.core import onboarding, scheduler
from freeall.core import state as st

TZ = dt.timezone(dt.timedelta(hours=8))
runner = CliRunner()


def test_states_and_backoff():
    state = st.load()
    o = cat.get("pixai")
    t0 = dt.datetime(2026, 12, 12, 9, 0, tzinfo=TZ)
    assert onboarding.status_of(state, "pixai") == "pending"
    with pytest.raises(ValueError):
        onboarding.mark(state, o, "failed", now=t0)  # a failure needs a reason
    r1 = onboarding.mark(state, o, "failed", reason="Email code never arrived", now=t0)
    assert r1["attempts"] == 1 and r1["next_retry"].startswith("2026-12-13")
    assert not onboarding.retry_due(r1, t0 + dt.timedelta(hours=1))
    assert onboarding.retry_due(r1, t0 + dt.timedelta(days=1, minutes=1))
    r2 = onboarding.mark(state, o, "failed", reason="again", now=t0 + dt.timedelta(days=1))
    assert r2["attempts"] == 2 and r2["next_retry"].startswith("2026-12-16")
    r3 = onboarding.mark(state, o, "failed", reason="third", now=t0 + dt.timedelta(days=4))
    assert r3["gave_up"] and not onboarding.retry_due(r3, t0 + dt.timedelta(days=30))
    assert onboarding.mark(state, o, "pending", now=t0)["attempts"] == 0
    r = onboarding.mark(state, o, "needs_human", steps=["phone"], now=t0)
    assert r["steps"] == ["phone"] and any(t["kind"] == "signup" and not t.get("done") for t in state["todos"])
    onboarding.mark(state, o, "signed_up", account="demo@example.com", now=t0)
    assert state["channels"]["pixai"]["account"] == "demo@example.com"
    assert all(t.get("done") for t in state["todos"] if t["kind"] == "signup")


def test_mark_refuses_secrets():
    with pytest.raises(ValueError):
        onboarding.mark(st.load(), cat.get("pixai"), "failed", reason="password: hunter2hunter2")


def test_failed_signup_blocks_checkin_and_tracked_holding_counts_as_signed_up():
    cfg = cfgmod.load()
    cfg["channels"] = {"pixai": {"enabled": True}, "genspark": {"enabled": True}}
    state = st.load()
    now = dt.datetime(2026, 12, 12, 10, 0, tzinfo=TZ)
    assert "not signed up" in scheduler.is_due("pixai", cat.get("pixai"), cfg, state, now).reason
    onboarding.mark(state, cat.get("pixai"), "failed", reason="Captcha loop", now=now)
    d = scheduler.is_due("pixai", cat.get("pixai"), cfg, state, now)
    assert not d.due and "Captcha loop" in d.reason
    ext.track(state, cfg, cat.get("genspark"), account="demo@example.com")
    assert scheduler.is_due("genspark", cat.get("genspark"), cfg, state, now).due
    plan = ext.plan(cfg, state, now=now)
    assert plan["due"] == ["genspark"]
    assert next(c for c in plan["channels"] if c["id"] == "pixai")["reason"].startswith("sign-up failed")


def test_daily_retry_cap():
    cfg = cfgmod.load()
    cfg["channels"] = {"genspark": {"enabled": True}}
    state = st.load()
    o = cat.get("genspark")
    ext.track(state, cfg, o, account="demo@example.com")
    base = dt.datetime(2026, 12, 12, 9, 10, tzinfo=TZ)
    for i in range(3):
        assert scheduler.is_due("genspark", o, cfg, state, base + dt.timedelta(hours=i)).due
        ext.record(state, o, "failed", note="not granted", at=(base + dt.timedelta(hours=i)).isoformat())
    d = scheduler.is_due("genspark", o, cfg, state, base + dt.timedelta(hours=4))
    assert not d.due and "3x" in d.reason
    assert scheduler.is_due("genspark", o, cfg, state, base + dt.timedelta(days=1)).due


def test_queue_orders_and_picks_next():
    state = st.load()
    offers = cat.load()
    elig = {o.id for o in cat.eligible(offers, "US", ["email", "github", "google"])}
    onboarding.mark(state, cat.get("deepgram-200"), "skipped")
    q = onboarding.queue(state, offers, elig)
    assert q["counts"]["skipped"] == 1 and q["next"] in elig and q["next"] != "deepgram-200"
    first = next(i for i in q["items"] if i["id"] == q["next"])
    assert first["tier"] == "S"  # highest value first


def test_onboard_cli_flow():
    runner.invoke(app, ["init", "--yes", "--region", "US", "--accept", "email,github,google", "--json"])
    r = runner.invoke(app, ["onboard", "next", "--json"])
    assert r.exit_code == 0, r.output
    nxt = json.loads(r.output)
    assert nxt["status"] == "next" and nxt["offer"]["id"] and nxt["then"]
    oid = nxt["offer"]["id"]
    r = runner.invoke(app, ["onboard", "mark", oid, "--status", "failed", "--json"])
    assert r.exit_code == 1 and "reason" in json.loads(r.output)["message"]
    r = runner.invoke(app, ["onboard", "mark", oid, "--status", "failed", "--reason", "No verification mail", "--json"])
    assert r.exit_code == 0 and json.loads(r.output)["status"] == "failed"
    r = runner.invoke(app, ["onboard", "next", "--json"])
    assert json.loads(r.output)["offer"]["id"] != oid  # failed one waits for its back-off
    r = runner.invoke(app, ["onboard", "mark", "pixai", "--status", "signed_up", "--account", "demo@example.com"])
    assert r.exit_code == 0 and "signed_up" in r.output
    assert cfgmod.load()["channels"]["pixai"]["enabled"] is True
    r = runner.invoke(app, ["onboard", "list", "--status", "failed", "--json"])
    assert [i["id"] for i in json.loads(r.output)["items"]] == [oid]


def test_blocked_failed_signup_is_not_retried():
    import datetime as dt

    from freeall import catalog as cat
    from freeall.core import clock, onboarding

    state: dict = {"runs": [], "channels": {}, "todos": [], "signups": {}}
    o = cat.get("oracle-always-free")
    t0 = clock.now() - dt.timedelta(days=5)
    onboarding.mark(state, o, "failed", reason="card declined", now=t0)
    q = onboarding.queue(state, cat.load(), {o.id})
    assert q["next"] == o.id or any(i["id"] == o.id and i["retry_due"] for i in q["items"])
    state["channels"][o.id] = {"account_status": "blocked"}
    q = onboarding.queue(state, cat.load(), {o.id})
    row = next(i for i in q["items"] if i["id"] == o.id)
    assert row["blocked"] and not row["retry_due"] and q["next"] != o.id
