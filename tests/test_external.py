"""The external-agent path: plan -> (agent does the work) -> record / track / import -> report."""

import datetime as dt
import json

import pytest
from typer.testing import CliRunner

from freeall import catalog as cat
from freeall import report
from freeall.cli import app
from freeall.core import clock
from freeall.core import config as cfgmod
from freeall.core import external as ext
from freeall.core import state as st

runner = CliRunner()
TZ = dt.timezone(dt.timedelta(hours=8))


def j(r):
    assert r.exit_code == 0, r.output
    return json.loads(r.output)


def test_track_enables_checkin_and_plan_lists_it():
    out = j(runner.invoke(app, ["track", "pixai", "--account", "me@example.com", "--json"]))
    assert out["account"] == "me@example.com" and out["account_status"] == "active"
    assert cfgmod.load()["channels"]["pixai"]["enabled"] is True
    plan = j(runner.invoke(app, ["plan", "--json"]))
    row = next(c for c in plan["channels"] if c["id"] == "pixai")
    assert row["due"] and row["account"] == "me@example.com" and row["url"].startswith("https://")


def test_record_marks_done_and_plan_skips_it():
    runner.invoke(app, ["track", "pixai"])
    rec = j(
        runner.invoke(
            app,
            [
                "record",
                "pixai",
                "--status",
                "ok",
                "--gained",
                "10,000",
                "--balance",
                "53000",
                "--unit",
                "credits",
                "--streak",
                "2",
                "--json",
            ],
        )
    )
    assert rec["gained"] == 10000 and rec["streak"] == 2 and rec["via"] == "agent"
    ch = st.load()["channels"]["pixai"]
    assert ch["balance"] == 53000 and ch["last_ok"] and ch["as_of"]
    plan = j(runner.invoke(app, ["plan", "--json"]))
    assert "pixai" not in plan["due"]


def test_record_cooldown_sets_next_eligible(monkeypatch):
    monkeypatch.setenv("FREEALL_TZ", "Asia/Shanghai")
    runner.invoke(app, ["track", "dreamina"])
    rec = j(runner.invoke(app, ["record", "dreamina", "--status", "ok", "--at", "2026-12-12T14:05:00+08:00", "--json"]))
    assert rec["next_eligible"].startswith("2026-12-13T14:05")


def test_forbidden_channel_done_by_hand_is_not_due_again():
    runner.invoke(app, ["track", "altare"])
    assert "altare" in j(runner.invoke(app, ["plan", "--json"]))["due"]
    runner.invoke(app, ["record", "altare", "--status", "ok", "--via", "human"])
    assert "altare" not in j(runner.invoke(app, ["plan", "--json"]))["due"]


@pytest.mark.parametrize(
    "note",
    [
        "key " + "sk-" + "proj-" + "a" * 24,  # built at runtime so the privacy scan of the repo stays clean
        "code ABCDE-FGHIJ-KLMNO-PQRST-UVWXY",
        "password: " + "x" * 12,
        "gh" + "p_" + "b" * 36,
    ],
)
def test_secrets_are_refused(note):
    r = runner.invoke(app, ["record", "pixai", "--status", "ok", "--note", note, "--json"])
    assert r.exit_code == 1 and "secret" in r.output
    assert st.load()["runs"] == []


def test_vault_reference_is_fine_but_secret_ref_is_not():
    ok = runner.invoke(
        app,
        [
            "track",
            "deepgram-200",
            "--credential-ref",
            "vault " + "-".join(["0" * 8, "0" * 4, "0" * 4, "0" * 4, "0" * 12]),
        ],
    )
    assert ok.exit_code == 0, ok.output
    bad = runner.invoke(app, ["track", "deepgram-200", "--credential-ref", "sk-" + "c" * 30])
    assert bad.exit_code == 1


def test_needs_user_becomes_todo_and_resolves():
    runner.invoke(app, ["track", "e2b-100", "--account-status", "needs_user", "--note", "Verify a card to unlock"])
    todos = [t for t in st.load()["todos"] if not t.get("done")]
    assert todos and todos[0]["channel"] == "e2b-100"
    runner.invoke(app, ["track", "e2b-100", "--account-status", "active"])
    assert not [t for t in st.load()["todos"] if not t.get("done")]


def test_import_is_all_or_nothing(tmp_path):
    bad = {"accounts": [{"id": "pixai"}], "results": [{"id": "no-such-offer", "status": "ok"}]}
    f = tmp_path / "bad.json"
    f.write_text(json.dumps(bad))
    r = runner.invoke(app, ["import", str(f), "--json"])
    assert r.exit_code == 1 and st.load()["channels"] == {}
    good = {
        "accounts": [
            {"id": "pixai", "account": "me@example.com"},
            {"id": "deepgram-200", "balance": 200, "unit": "USD"},
        ],
        "results": [{"id": "pixai", "status": "ok", "gained": 10000, "balance": 20000}],
    }
    f.write_text(json.dumps(good))
    out = j(runner.invoke(app, ["import", str(f), "--json"]))
    assert out["recorded"] == 1 and set(out["tracked"]) == {"pixai", "deepgram-200"}
    rows = j(runner.invoke(app, ["accounts", "--json"]))
    assert {r["id"] for r in rows} == {"pixai", "deepgram-200"}


def test_backfilled_older_result_does_not_overwrite_newer():
    o = cat.get("pixai")
    state = st.load()
    ext.record(state, o, "ok", balance=200, at="2026-12-12T09:00:00+08:00")
    ext.record(state, o, "ok", balance=100, at="2026-12-11T09:00:00+08:00")
    assert state["channels"]["pixai"]["balance"] == 200
    assert [r["balance"] for r in state["runs"]] == [100, 200]
    assert state["channels"]["pixai"]["as_of"].startswith("2026-12-12")  # as_of follows the newest result


def test_local_catalog_overlay(freeall_home):
    d = freeall_home / "catalog"
    d.mkdir(parents=True)
    offer = cat.get("deepgram-200").data | {"id": "my-hackathon-perk", "name": "My hackathon perk"}
    import yaml

    (d / "my-hackathon-perk.yaml").write_text(yaml.safe_dump(offer))
    assert cat.get("my-hackathon-perk").local is True
    assert "my-hackathon-perk" not in {o.id for o in cat.load(local=False)}
    assert cat.validate(local=True).ok
    (d / "deepgram-200.yaml").write_text(yaml.safe_dump(cat.get("deepgram-200").data))
    assert not cat.validate(local=True).ok  # may not shadow a public id
    r = runner.invoke(app, ["track", "my-hackathon-perk", "--expires", "2026-12-20", "--json"])
    assert r.exit_code == 0, r.output


def test_report_shows_held_items_ending_soon_and_counts_only_todays_work():
    cfg, state = cfgmod.load(), st.load()
    now = dt.datetime(2026, 12, 12, 16, 0, tzinfo=TZ)
    ext.track(state, cfg, cat.get("deepgram-200"), account="me@example.com", expires="2026-12-20")
    ext.track(state, cfg, cat.get("kling"))
    ext.track(state, cfg, cat.get("pixai"))
    ext.record(state, cat.get("kling"), "ok", at="2026-12-01T10:00:00+08:00")  # monthly, done this month
    ctx = report.build_context(cfg, state, now=now, generated=now)
    assert [u["id"] for u in ctx["use_soon"]] == ["deepgram-200"] and ctx["use_soon"][0]["days"] == 8
    assert ctx["summary"]["total"] == 1 and ctx["summary"]["pending"] == ["PixAI"]
    ext.track(state, cfg, cat.get("e2b-100"), account_status="needs_user", note="Verify a card")
    assert report.build_context(cfg, state, now=now, generated=now)["summary"]["attention"] == 1
    ext.track(state, cfg, cat.get("runway-welcome"), expires="2026-12-01")
    later = {a["id"]: a for a in report.build_context(cfg, state, now=now, generated=now)["assets"]}
    assert later["runway-welcome"]["account_status"] == "expired"
    html = report.render(ctx)
    assert "me@example.com" in html and "Use it before it ends" in html and "到期前用掉" in html


def test_report_out_directory_writes_dated_and_latest(tmp_path):
    out = j(runner.invoke(app, ["report", "--out", str(tmp_path / "rep"), "--lang", "zh", "--json"]))
    assert out["path"].endswith(".html") and (tmp_path / "rep" / "latest.html").exists()
    assert 'data-lang="zh"' in (tmp_path / "rep" / "latest.html").read_text(encoding="utf-8")


def test_timezone_decides_today(monkeypatch):
    monkeypatch.setenv("FREEALL_TZ", "Asia/Shanghai")
    assert clock.now().utcoffset() == dt.timedelta(hours=8)
    state = {"runs": [{"ts": "2026-12-11T17:30:00+00:00", "channel": "x", "action": "checkin", "status": "ok"}]}
    assert st.runs_on(state, dt.date(2026, 12, 12))  # 01:30 on the 12th in Shanghai
    r = runner.invoke(app, ["init", "--yes", "--region", "CN", "--timezone", "Mars/Olympus", "--json"])
    assert r.exit_code != 0


def test_missing_playwright_fails_fast_without_retries(monkeypatch):
    from freeall.adapters import _browser
    from freeall.core import runner as rn
    from freeall.core.human import HumanGate
    from freeall.core.retry import SetupError

    def boom():
        raise SetupError("Playwright is not installed.")

    monkeypatch.setattr(_browser, "require_playwright", boom)
    sleeps = []
    monkeypatch.setattr("freeall.core.retry.time.sleep", sleeps.append)
    cfg, state = cfgmod.load(), st.load()
    res = rn.run_action("balance", cat.get("pixai"), cfg, state, HumanGate(False))
    assert res["status"] == "failed" and "Playwright" in res["message"] and sleeps == []
