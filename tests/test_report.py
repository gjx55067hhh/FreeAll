import json
import re

from freeall import report


def test_demo_report_renders_all_sections(tmp_path):
    cfg, state = report.demo()
    ctx = report.build_context(cfg, state, now=report.DEMO_NOW)
    assert ctx["summary"]["gained"]["credits"] == 18100
    assert ctx["summary"]["failed"] == 1  # kling login expired
    assert any(h["kind"] == "login" for h in ctx["human"])
    assert any(e["id"] == "muse-ember-free-week" for e in ctx["expiring"])
    html = report.render(ctx)
    for anchor in ('id="today"', 'id="assets"', 'id="todo"', 'id="settings"'):
        assert anchor in html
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
