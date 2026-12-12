import datetime as dt
import plistlib
import random

import pytest

from freeall import catalog as cat
from freeall.core import config as cfgmod
from freeall.core import scheduler
from freeall.core import state as st
from freeall.core.human import HumanGate
from freeall.core.retry import LoginExpired, NeedsHuman, TransientError, backoff_delays, retry

TZ = dt.timezone(dt.timedelta(hours=8))


def test_retry_recovers_from_transient_errors():
    calls, sleeps = [], []

    def flaky():
        calls.append(1)
        if len(calls) < 3:
            raise TransientError("blip")
        return "done"

    assert retry(flaky, attempts=3, sleep=sleeps.append, rng=random.Random(1)) == "done"
    assert len(calls) == 3 and len(sleeps) == 2


def test_retry_does_not_retry_login_expired():
    calls = []

    def f():
        calls.append(1)
        raise LoginExpired("gone")

    with pytest.raises(LoginExpired):
        retry(f, attempts=5, sleep=lambda s: None)
    assert len(calls) == 1


def test_backoff_is_capped_and_growing_bound():
    d = backoff_delays(6, base=2, cap=10, rng=random.Random(0))
    assert len(d) == 5 and all(0 <= x <= 10 for x in d)


def test_human_gate_non_interactive_raises():
    with pytest.raises(NeedsHuman) as e:
        HumanGate(interactive=False).wait("card", "verify card")
    assert e.value.kind == "card"
    with pytest.raises(ValueError):
        HumanGate(interactive=True, ask=lambda p: "123").value("card")
    assert HumanGate(interactive=True, ask=lambda p: " 4242 ").value("email_code") == "4242"


def test_config_roundtrip_and_settings():
    cfg = cfgmod.load()
    assert cfg["schedule"]["time"] == "09:10" and cfg["serve"]["token"]
    cfgmod.apply_settings(cfg, {"time": "08:30", "channels": {"pixai": {"enabled": True, "time": "07:00"}}})
    cfgmod.save(cfg)
    again = cfgmod.load()
    assert again["schedule"]["time"] == "08:30"
    assert cfgmod.channel_time(again, "pixai") == "07:00"
    with pytest.raises(ValueError):
        cfgmod.apply_settings(again, {"time": "25:99"})
    with pytest.raises(ValueError):
        cfgmod.apply_settings(again, {"channels": {"../etc": {"enabled": True}}})


def _cfg(**channels):
    cfg = cfgmod.load()
    cfg["channels"] = channels
    return cfg


def test_is_due_daily_and_cooldown():
    pixai, dreamina, altare = cat.get("pixai"), cat.get("dreamina"), cat.get("altare")
    cfg = _cfg(pixai={"enabled": True}, dreamina={"enabled": True}, altare={"enabled": True})
    held = {"account": "demo@example.com"}
    state = {"runs": [], "channels": {"pixai": dict(held), "dreamina": dict(held), "altare": dict(held)}, "todos": []}
    early = dt.datetime(2026, 12, 12, 8, 0, tzinfo=TZ)
    later = dt.datetime(2026, 12, 12, 9, 30, tzinfo=TZ)
    assert not scheduler.is_due("pixai", pixai, cfg, state, early).due
    assert scheduler.is_due("pixai", pixai, cfg, state, later).due
    state["runs"].append({"ts": later.isoformat(), "channel": "pixai", "action": "checkin", "status": "ok"})
    assert scheduler.is_due("pixai", pixai, cfg, state, later + dt.timedelta(hours=1)).reason == "done today"
    state["channels"]["dreamina"] = {**held, "next_eligible": (later + dt.timedelta(hours=4)).isoformat()}
    assert not scheduler.is_due("dreamina", dreamina, cfg, state, later).due
    assert scheduler.is_due("dreamina", dreamina, cfg, state, later + dt.timedelta(hours=5)).due
    assert "forbids" in scheduler.is_due("altare", altare, cfg, state, later).reason
    state["channels"]["pixai"] = {**held, "login_expired": later.isoformat()}
    assert "login expired" in scheduler.is_due("pixai", pixai, cfg, state, later).reason


def test_is_due_monthly():
    kling = cat.get("kling")
    cfg = _cfg(kling={"enabled": True})
    now = dt.datetime(2026, 12, 12, 10, 0, tzinfo=TZ)
    state = {"runs": [], "channels": {"kling": {"last_ok": "2026-12-01T09:10:00+08:00"}}, "todos": []}
    assert not scheduler.is_due("kling", kling, cfg, state, now).due
    assert scheduler.is_due("kling", kling, cfg, state, now.replace(year=2027, month=1, day=1)).due


def test_cron_render_and_merge_is_idempotent(tmp_path):
    block = scheduler.render_cron("09:10", True, ["/usr/bin/freeall", "checkin", "--due"], tmp_path / "log")
    assert "10 9 * * *" in block and "17 * * * *" in block
    existing = "0 1 * * * backup\n"
    once = scheduler.merge_crontab(existing, block)
    twice = scheduler.merge_crontab(once, block)
    assert once == twice and once.count(scheduler.MARK_BEGIN) == 1 and "backup" in once
    assert scheduler.MARK_BEGIN not in scheduler.merge_crontab(once, "")


def test_launchd_plist_is_valid(tmp_path):
    xml = scheduler.render_launchd("09:10", True, ["/usr/local/bin/freeall", "checkin"], tmp_path / "log")
    pl = plistlib.loads(xml.encode())
    assert pl["Label"] == scheduler.LAUNCHD_LABEL
    assert pl["StartCalendarInterval"][0] == {"Hour": 9, "Minute": 10}
    assert len(pl["StartCalendarInterval"]) == 24


def test_schtasks_commands():
    cmds = scheduler.render_schtasks("09:10", False, ["C:\\py\\freeall.exe", "checkin"])
    assert cmds[0][:6] == ["schtasks", "/Create", "/F", "/SC", "DAILY", "/ST"] and len(cmds) == 1


def test_state_records_todos_for_expired_login():
    state = st.load()
    st.record(state, "pixai", "checkin", {"status": "login_expired", "message": "x"})
    assert state["channels"]["pixai"]["login_expired"]
    assert [t for t in state["todos"] if not t.get("done")][0]["kind"] == "login"
    st.record(state, "pixai", "checkin", {"status": "ok", "balance": 10})
    assert "login_expired" not in state["channels"]["pixai"]
    assert all(t.get("done") for t in state["todos"])
    st.save(state)
    assert st.load()["channels"]["pixai"]["balance"] == 10
