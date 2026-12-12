import json

from typer.testing import CliRunner

from freeall.cli import app
from freeall.core import config as cfgmod

runner = CliRunner()


def test_init_noninteractive_enables_checkins():
    r = runner.invoke(
        app,
        ["init", "--yes", "--email", "demo@example.com", "--region", "US", "--accept", "email,github,google", "--json"],
    )
    assert r.exit_code == 0, r.output
    out = json.loads(r.output)
    assert "pixai" in out["enabled"] and "oracle-always-free" not in out["eligible"]["evergreen"]
    assert cfgmod.load()["profile"]["region"] == "US"


def test_init_without_answers_asks_agent():
    r = runner.invoke(app, ["init"])
    assert r.exit_code == 2 and json.loads(r.output)["status"] == "needs_input"


def test_schedule_asks_for_time_when_not_given():
    r = runner.invoke(app, ["schedule", "--json"])
    assert r.exit_code == 2
    q = json.loads(r.output)
    assert q["default"] == "09:10" and "09:10" in q["question"]


def test_schedule_print_with_per_channel_time():
    r = runner.invoke(app, ["schedule", "--time", "08:45", "--channel", "dreamina=14:10", "--kind", "cron", "--print"])
    assert r.exit_code == 0, r.output
    assert "45 8 * * *" in r.output
    cfg = cfgmod.load()
    assert cfg["schedule"]["time"] == "08:45" and cfg["channels"]["dreamina"]["time"] == "14:10"


def test_bad_time_rejected():
    r = runner.invoke(app, ["schedule", "--time", "9am", "--print"])
    assert r.exit_code != 0


def test_list_and_show():
    r = runner.invoke(app, ["list", "--category", "evergreen", "--json"])
    assert r.exit_code == 0 and all(x["category"] == "evergreen" for x in json.loads(r.output))
    r = runner.invoke(app, ["show", "altare"])
    assert "forbid" in r.output


def test_checkin_dry_run_and_demo_report(tmp_path):
    runner.invoke(app, ["init", "--yes", "--region", "JP", "--accept", "email", "--json"])
    r = runner.invoke(app, ["checkin", "--dry-run", "--json"])
    assert r.exit_code == 0, r.output
    statuses = {x["channel"]: x["status"] for x in json.loads(r.output)}
    assert statuses["altare"] == "reminder" and statuses["pixai"] == "skipped"
    out = tmp_path / "demo.html"
    r = runner.invoke(app, ["report", "--demo", "--out", str(out)])
    assert r.exit_code == 0 and out.exists()


def test_settings_apply_from_snippet():
    snippet = 'schedule:\n  time: "07:30"\nchannels:\n  pixai:\n    enabled: true\n    time: "06:00"\n'
    r = runner.invoke(app, ["settings", "apply", "-"], input=snippet)
    assert r.exit_code == 0, r.output
    cfg = cfgmod.load()
    assert cfg["schedule"]["time"] == "07:30" and cfg["channels"]["pixai"] == {"enabled": True, "time": "06:00"}
