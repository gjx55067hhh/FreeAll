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


def test_doctor_json_lists_checks_and_steps():
    r = runner.invoke(app, ["doctor", "--agent", "codex", "--browser", "agent", "--json"])
    assert r.exit_code == 0, r.output
    rep = json.loads(r.output)
    assert {c["id"] for c in rep["checks"]} >= {"python", "home", "config", "playwright", "scheduler", "mcp"}
    ids = [s["id"] for s in rep["steps"]]
    assert ids.index("init") < ids.index("onboard") < ids.index("schedule") < ids.index("daily")
    assert "mcp_servers.freeall" in rep["mcp_setup"]["snippet"]
    assert rep["next"]["id"] in ids
    text = runner.invoke(app, ["doctor"]).output
    assert "Next steps" in text


def test_init_stores_agent_and_browser():
    r = runner.invoke(
        app, ["init", "--yes", "--region", "US", "--agent", "claude-code", "--browser", "agent", "--json"]
    )
    assert r.exit_code == 0, r.output
    assert cfgmod.load()["agent"] == {"name": "claude-code", "browser": "agent"}
    assert runner.invoke(app, ["init", "--yes", "--agent", "nope"]).exit_code != 0


def test_schedule_propose_and_agent_managed():
    runner.invoke(app, ["init", "--yes", "--region", "US", "--browser", "agent", "--json"])
    r = runner.invoke(app, ["schedule", "--propose", "--json"])
    assert r.exit_code == 2
    prop = json.loads(r.output)
    assert prop["time"] == "09:10" and prop["mode"] == "agent" and prop["max_attempts"] == 3
    assert any("evening" in x["what"] for x in prop["runs"]) and "09:10" in prop["question"]
    r = runner.invoke(app, ["schedule", "--time", "08:30", "--agent-managed", "--json"])
    assert r.exit_code == 0 and json.loads(r.output)["kind"] == "agent"
    assert cfgmod.load()["schedule"]["installed"] == "agent"


def test_list_has_group_cadence_region():
    r = runner.invoke(app, ["list", "--group", "llm-api", "--json"])
    rows = json.loads(r.output)
    assert rows and all(x["group"] == "llm-api" and x["cadence"] and x["region"] for x in rows)


def test_rerunning_init_keeps_disabled_channels_off():
    runner.invoke(app, ["init", "--yes", "--region", "US", "--json"])
    cfg = cfgmod.load()
    cfg["channels"]["pixai"]["enabled"] = False
    cfgmod.save(cfg)
    runner.invoke(app, ["init", "--yes", "--region", "US", "--json"])
    assert cfgmod.load()["channels"]["pixai"]["enabled"] is False
    runner.invoke(app, ["init", "--yes", "--region", "US", "--enable", "pixai", "--json"])
    assert cfgmod.load()["channels"]["pixai"]["enabled"] is True
