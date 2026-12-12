"""The rendered report has no overlapping text, no horizontal overflow and readable contrast at every width
(390 iPhone, 768 tablet, 1024, 1280, 1440 desktop), collapsed and fully expanded, with motion on and off.

Needs Playwright + Chromium; skipped when they are missing (CI installs them on Linux)."""

from __future__ import annotations

from pathlib import Path

import pytest

from freeall import report

from .layout_check import WIDTHS, check_page, problems

sync_api = pytest.importorskip("playwright.sync_api")


@pytest.fixture(scope="module")
def browser():
    with sync_api.sync_playwright() as p:
        try:
            b = p.chromium.launch()
        except Exception as e:  # noqa: BLE001 - Chromium not downloaded
            pytest.skip(f"Chromium not available: {e}")
        yield b
        b.close()


@pytest.fixture(scope="module")
def demo_html(tmp_path_factory) -> Path:
    cfg, state = report.demo()
    ctx = report.build_context(cfg, state, now=report.DEMO_NOW, generated=report.DEMO_NOW)
    out = tmp_path_factory.mktemp("rep")
    paths = {}
    for lang in ("en", "zh"):
        ctx["lang"] = lang
        paths[lang] = report.write(dict(ctx), out / f"demo-{lang}.html")
    return out


def _open(browser, html: Path, width: int, motion: bool = False):
    mobile = width < 700
    pg = browser.new_page(
        viewport={"width": width, "height": 900},
        is_mobile=mobile,
        has_touch=mobile,
        reduced_motion="no-preference" if motion else "reduce",
    )
    pg.goto(html.resolve().as_uri())
    return pg


def test_checker_catches_text_spilling_onto_text(browser, tmp_path):
    """Guard for the checker itself: the 2026-12-13 audit bug (line-clamp without overflow:hidden) must fail."""
    html = tmp_path / "bad.html"
    html.write_text(
        "<div style='width:160px;font:16px sans-serif'>"
        "<div style='display:-webkit-box;-webkit-line-clamp:2;-webkit-box-orient:vertical;overflow:visible;"
        "max-height:40px;line-height:20px'>Merry Shipmas hackathon with OpenAI credits for everyone</div>"
        "<div style='line-height:20px'>Ends 2026-12-19</div></div>",
        encoding="utf-8",
    )
    pg = _open(browser, html, 400)
    res = check_page(pg)
    pg.close()
    assert res["overlaps"], "the layout checker no longer detects overlapping text"
    html.write_text(html.read_text().replace("overflow:visible", "overflow:hidden"), encoding="utf-8")
    pg = _open(browser, html, 400)
    assert not check_page(pg)["overlaps"]
    pg.close()


@pytest.mark.parametrize("lang", ["en", "zh"])
@pytest.mark.parametrize("width", WIDTHS)
def test_report_layout_collapsed(browser, demo_html, width, lang):
    pg = _open(browser, demo_html / f"demo-{lang}.html", width)
    pg.wait_for_timeout(150)
    res = check_page(pg)
    pg.close()
    assert res["texts"] > 100
    assert problems(res) == []


@pytest.mark.parametrize("lang", ["en", "zh"])
@pytest.mark.parametrize("width", WIDTHS)
def test_orbit_legend_clears_the_tiles(browser, demo_html, width, lang):
    """The legend under the hero ring is absolutely placed, so it can sit on the tiles without any text touching."""
    pg = _open(browser, demo_html / f"demo-{lang}.html", width)
    gap = pg.evaluate(
        "document.querySelector('.tiles').getBoundingClientRect().top"
        " - document.querySelector('.orbit .cap').getBoundingClientRect().bottom"
    )
    pg.close()
    assert gap >= 8, f"orbit legend runs into the tiles by {-gap:.0f}px at {width}px ({lang})"


@pytest.mark.parametrize("width", [390, 1024, 1440])
def test_report_layout_expanded_with_motion(browser, demo_html, width):
    """Every 'show all' pressed and every holding row opened, after the reveal/count-up animations ran."""
    pg = _open(browser, demo_html / "demo-zh.html", width, motion=True)
    pg.evaluate(
        "document.querySelectorAll('.reveal').forEach(e=>e.classList.add('in'));"
        "document.querySelectorAll('#hmore,#dmore').forEach(b=>b.click());"
        "document.querySelectorAll('details.h').forEach(d=>d.open=true);"
    )
    pg.wait_for_timeout(1500)
    res = check_page(pg)
    pg.close()
    assert problems(res) == []


def test_filters_restore_collapsed_list_on_mobile(browser, demo_html):
    """Audit m12: after filtering and resetting, the 390 px list is collapsed again."""
    pg = _open(browser, demo_html / "demo-en.html", 390)
    count = "Array.from(document.querySelectorAll('details.h')).filter(d=>getComputedStyle(d).display!=='none').length"
    before = pg.evaluate(count)
    pg.click("#holdings [data-filter=hstatus] [data-v=active]")
    pg.click("#holdings [data-filter=hstatus] [data-v=all]")
    assert pg.evaluate(count) == before < pg.evaluate("document.querySelectorAll('details.h').length")
    pg.close()
