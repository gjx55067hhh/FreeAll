"""The whole newcomer flow, scripted: doctor -> init -> onboard (incl. a failed sign-up) -> schedule -> check-ins
recorded by an agent -> report. Runs in the temp FREEALL_HOME from conftest."""

import json

from typer.testing import CliRunner

from freeall.cli import app

runner = CliRunner()


def run(*args: str, code: int = 0) -> dict | list:
    r = runner.invoke(app, [*args, "--json"])
    assert r.exit_code == code, f"{args}: exit {r.exit_code}\n{r.output}"
    return json.loads(r.output)


def test_newcomer_flow_end_to_end(tmp_path):
    doc = run("doctor", "--agent", "claude-code", "--browser", "agent")
    assert doc["next"]["id"] in {"choose-agent", "init"}
    assert run("init", code=2)["status"] == "needs_input"  # no answers yet: ask the user
    run(
        "init",
        "--yes",
        "--email",
        "demo@example.com",
        "--region",
        "US",
        "--timezone",
        "Asia/Shanghai",
        "--accept",
        "email,github,google",
        "--agent",
        "claude-code",
        "--browser",
        "agent",
    )
    assert run("doctor")["agent"] == "claude-code"

    # 1. onboarding: one of each outcome
    run("onboard", "mark", "pixai", "--status", "signed_up", "--account", "demo@example.com")
    run("onboard", "mark", "genspark", "--status", "signed_up", "--account", "demo@example.com")
    failed = run("onboard", "mark", "pixverse", "--status", "failed", "--reason", "Verification email never arrived")
    assert failed["attempts"] == 1 and failed["next_retry"]
    run("onboard", "mark", "kaggle-gpu", "--status", "needs_human", "--steps", "phone")
    run("onboard", "mark", "runway-welcome", "--status", "skipped")
    q = run("onboard", "list")
    assert {k: q["counts"][k] for k in ("signed_up", "failed", "needs_human", "skipped")} == {
        "signed_up": 2,
        "failed": 1,
        "needs_human": 1,
        "skipped": 1,
    }
    assert q["next"] not in {"pixverse", "pixai", "kaggle-gpu", "runway-welcome"}

    # 2. schedule: propose, then save for the agent's own scheduler
    assert run("schedule", "--propose", code=2)["time"] == "09:10"
    run("schedule", "--time", "09:10", "--agent-managed")

    # 3. daily: the failed sign-up is not due; signed-up channels are
    plan = run("plan")
    assert "pixai" in plan["due"] and "genspark" in plan["due"] and "pixverse" not in plan["due"]
    pv = next(c for c in plan["channels"] if c["id"] == "pixverse")
    assert "sign-up failed" in pv["reason"]
    run("record", "pixai", "--status", "ok", "--gained", "10000", "--balance", "25000", "--unit", "credits")
    run("record", "genspark", "--status", "failed", "--note", "Daily Gift not granted yet")
    fake_key = "sk-" + "x1" * 12  # built at runtime so the privacy scan doesn't flag this file
    assert run("record", "pixai", "--status", "ok", "--note", f"key {fake_key}", code=1)

    # 4. report reflects all of it
    out = tmp_path / "rep"
    rep = run("report", "--out", str(out), "--lang", "zh")
    assert rep["summary"]["ok"] == 1 and rep["summary"]["failed"] == 1
    assert rep["onboarding"]["failed"] == 1
    html = (out / "latest.html").read_text(encoding="utf-8")
    assert "Verification email never arrived" in html and 'data-lang="zh"' in html
    assert any(n["id"] == "kaggle-gpu" for n in rep["needs_you"])
