"""Bad input never ends in a traceback: --json gets a JSON error and a non-zero exit (audit M4, m1, m2, m8, m13)."""

import datetime as dt
import json

import pytest
from typer.testing import CliRunner

from freeall import catalog as cat
from freeall.cli import app
from freeall.core import clock, onboarding, scheduler

runner = CliRunner()


def invoke(*args: str) -> tuple[int, dict]:
    r = runner.invoke(app, list(args))
    assert "Traceback" not in r.output, r.output
    return r.exit_code, json.loads(r.stdout)


@pytest.mark.parametrize(
    "config",
    ["channels: [oops\n", "channels: {pixai: yes-please}\n", "- a\n- b\n", "schedule: {time: '9am'}\n"],
)
def test_bad_config_is_a_json_error(freeall_home, config):
    freeall_home.mkdir(parents=True, exist_ok=True)
    (freeall_home / "config.yaml").write_text(config, encoding="utf-8")
    for cmd in (["plan"], ["report"], ["list", "--eligible"]):
        code, out = invoke(*cmd, "--json")
        assert code == 1 and out["status"] == "error" and out["error"] == "bad_config", (cmd, out)
        assert out["hint"]


def test_doctor_diagnoses_bad_config_instead_of_crashing(freeall_home):
    freeall_home.mkdir(parents=True, exist_ok=True)
    (freeall_home / "config.yaml").write_text("timezone: Mars/Olympus\n", encoding="utf-8")
    code, out = invoke("doctor", "--json")
    assert code == 0 and out["status"] == "needs_setup"
    checks = {c["id"]: c for c in out["checks"]}
    assert not checks["config"]["ok"] and "Mars/Olympus" in checks["config"]["detail"]
    assert not checks["timezone"]["ok"]


@pytest.mark.parametrize("state", ['{"runs": [', "[]", '{"runs": {}}', '{"runs": [{"x": 1}]}'])
def test_bad_state_is_a_json_error(freeall_home, state):
    freeall_home.mkdir(parents=True, exist_ok=True)
    (freeall_home / "state.json").write_text(state, encoding="utf-8")
    for cmd in (["plan"], ["record", "pixai", "--status", "ok"]):
        code, out = invoke(*cmd, "--json")
        assert code == 1 and out["error"] == "bad_state", (cmd, out)


def test_unknown_id_is_a_json_error():
    code, out = invoke("show", "nope", "--json")
    assert code == 1 and out["error"] == "unknown_offer"
    r = runner.invoke(app, ["show", "nope"])
    assert r.exit_code == 1 and "Traceback" not in r.output and "unknown offer" in r.output


@pytest.mark.parametrize(
    "args",
    [
        ["schedule", "--time", "25:99", "--print", "--json"],
        ["report", "--date", "2999-12-20", "--json"],
        ["report", "--date", "2026-13-01", "--json"],
        ["record", "pixai", "--json"],
        ["nosuchcommand", "--json"],
    ],
)
def test_usage_errors_are_json_with_exit_2(args):
    code, out = invoke(*args)
    assert code == 2 and out["status"] == "usage_error" and out["message"]


def test_record_refuses_future_times():
    future = (clock.now() + dt.timedelta(hours=3)).isoformat(timespec="seconds")
    code, out = invoke("record", "pixverse", "--status", "ok", "--at", future, "--json")
    assert code == 1 and "future" in out["message"]
    past = (clock.now() - dt.timedelta(hours=1)).isoformat(timespec="seconds")
    code, out = invoke("record", "pixverse", "--status", "ok", "--at", past, "--json")
    assert code == 0


def test_early_failed_report_does_not_burn_an_attempt():
    state: dict = {"runs": [], "channels": {}, "todos": [], "signups": {}}
    o = cat.get("pixai")
    t0 = clock.now()
    r1 = onboarding.mark(state, o, "failed", reason="no email", now=t0)
    r2 = onboarding.mark(state, o, "failed", reason="still no email", now=t0 + dt.timedelta(hours=2))
    assert r1["attempts"] == r2["attempts"] == 1 and r2["early"] and r2["next_retry"] == r1["next_retry"]
    r3 = onboarding.mark(state, o, "failed", reason="again", now=t0 + dt.timedelta(days=2))
    assert r3["attempts"] == 2


def test_gave_up_reason_says_how_to_reset():
    state: dict = {"runs": [], "channels": {}, "todos": [], "signups": {}}
    o = cat.get("pixai")
    t = clock.now()
    for k in range(3):
        onboarding.mark(state, o, "failed", reason="x", now=t + dt.timedelta(days=5 * k))
    assert "--status pending" in (onboarding.blocks_checkin(state, "pixai") or "")


def test_cron_sets_cron_tz_for_the_configured_zone(tmp_path):
    block = scheduler.render_cron("09:10", True, ["freeall", "checkin"], tmp_path / "log", "America/Los_Angeles")
    lines = block.splitlines()
    assert "CRON_TZ=America/Los_Angeles" in lines
    assert lines.index("CRON_TZ=America/Los_Angeles") < next(i for i, x in enumerate(lines) if x.startswith("10 9 "))
    assert "CRON_TZ" not in scheduler.render_cron("09:10", True, ["freeall"], tmp_path / "log", None)


def test_cron_print_respects_init_timezone():
    runner.invoke(app, ["init", "--yes", "--timezone", "America/Los_Angeles", "--browser", "playwright", "--json"])
    code, out = invoke("schedule", "--time", "09:10", "--print", "--kind", "cron", "--json")
    assert code == 0 and "CRON_TZ=America/Los_Angeles" in out["entry"]


def test_machine_time_converts_for_launchd_and_schtasks():
    utc = dt.UTC
    hhmm, conv = scheduler.machine_time("09:10", "Asia/Shanghai", machine_tz=utc, on=dt.date(2026, 12, 13))
    assert (hhmm, conv) == ("01:10", True)
    hhmm, conv = scheduler.machine_time("09:10", "America/Los_Angeles", machine_tz=utc, on=dt.date(2026, 7, 1))
    assert hhmm == "16:10"  # PDT in July
    assert scheduler.machine_time("09:10", None) == ("09:10", False)


def test_schedule_print_in_agent_browser_mode_points_to_agent_managed():
    runner.invoke(app, ["init", "--yes", "--browser", "agent", "--json"])
    code, out = invoke("schedule", "--time", "09:10", "--print", "--json")
    assert code == 2 and out["entry"] is None and "--agent-managed" in out["then"]


def test_png_failure_is_reported_separately(monkeypatch, tmp_path):
    from freeall import report

    def boom(*a, **k):
        raise RuntimeError("PNG needs Playwright")

    monkeypatch.setattr(report, "screenshot", boom)
    code, out = invoke("report", "--demo", "--out", str(tmp_path), "--png", str(tmp_path / "x.png"), "--json")
    assert code == 0 and out["png"] is None and "Playwright" in out["png_error"]
