"""Regenerate the README images: the header banner and the report screenshots.

Everything is rendered from FreeAll's own demo data (``report.demo()``), so no real account,
email or balance can end up in an image. Needs Playwright + Chromium::

    python tools/readme_assets.py                      # banner + screenshots into docs/
    python tools/readme_assets.py --font-dir ~/fonts   # use Inter / Noto Sans SC files for the banner

The banner figures are computed from the catalog at build time and rounded down to "about" figures,
the same ones the README hero uses (tests/test_readme.py keeps the README honest).
"""

from __future__ import annotations

import argparse
import shutil
import subprocess
import tempfile
from pathlib import Path

from freeall import catalog as cat
from freeall import report

ROOT = Path(__file__).resolve().parents[1]
DOCS = ROOT / "docs"
SHOTS = DOCS / "screenshots"


def catalog_totals() -> dict[str, float]:
    offers = [o for o in cat.load(local=False) if not o.is_expired()]
    return {
        "offers": len(offers),
        "groups": len({o.group for o in offers}),
        "once": sum(o.value_once for o in offers),
        "monthly": sum(o.value_monthly for o in offers),
    }


def rounded(value: float, step: int) -> int:
    return int(round(value / step) * step)


def _font_faces(font_dir: Path | None) -> str:
    if not font_dir:
        return ""
    faces = []
    for family, name, weight in (
        ("Inter", "InterDisplay-ExtraBold.ttf", "800"),
        ("Inter", "Inter-Bold.ttf", "700"),
        ("Inter", "Inter-SemiBold.ttf", "600"),
        ("Inter", "Inter-Regular.ttf", "400"),
        ("Noto Sans SC", "NotoSansSC.ttf", "100 900"),
    ):
        hits = list(font_dir.rglob(name))
        if hits:
            faces.append(f"@font-face{{font-family:'{family}';src:url('{hits[0].as_uri()}');font-weight:{weight}}}")
    return "\n".join(faces)


BANNER = """<!doctype html><html><head><meta charset="utf-8"><style>
{faces}
html,body{{margin:0;background:transparent}}
body{{padding:18px 18px 30px;font-family:Inter,'Noto Sans SC','PingFang SC','Noto Sans CJK SC',system-ui,sans-serif}}
.card{{position:relative;width:960px;height:320px;border-radius:26px;overflow:hidden;background:#060709;
  border:1px solid rgba(255,255,255,.12);box-shadow:0 18px 40px -18px rgba(6,7,9,.55);color:#f4f6fb}}
.card:before{{content:"";position:absolute;inset:0;
  background:radial-gradient(420px 260px at 92% 10%,rgba(185,140,255,.28),transparent 70%),
    radial-gradient(460px 300px at 78% 105%,rgba(124,245,200,.20),transparent 70%),
    radial-gradient(520px 260px at -5% -10%,rgba(106,168,255,.20),transparent 70%)}}
.card:after{{content:"";position:absolute;inset:0;opacity:.5;
  background-image:linear-gradient(rgba(255,255,255,.035) 1px,transparent 1px),
    linear-gradient(90deg,rgba(255,255,255,.035) 1px,transparent 1px);background-size:32px 32px;
  -webkit-mask-image:radial-gradient(ellipse at 30% 40%,#000 20%,transparent 75%)}}
.in{{position:relative;z-index:1;padding:40px 48px}}
.logo{{height:40px;display:block}}
h1{{margin:34px 0 0;font-size:{h1}px;line-height:1.12;font-weight:800;letter-spacing:{ls};max-width:640px}}
.g{{background:linear-gradient(100deg,#7cf5c8,#6aa8ff 55%,#b98cff);-webkit-background-clip:text;background-clip:text;
  color:transparent}}
.sub{{margin-top:18px;font-size:17px;color:#aab2c3;font-weight:500}}
.sub b{{color:#e7ebf3;font-weight:650}}
.orbit{{position:absolute;right:46px;top:50px;width:220px;height:220px;z-index:1}}
.pill{{position:absolute;right:62px;bottom:30px;z-index:2;font-size:13px;color:#aab2c3;letter-spacing:.02em}}
</style></head><body><div class="card" id="banner">
<svg class="orbit" viewBox="0 0 120 120" aria-hidden="true">
  <circle cx="60" cy="60" r="48" fill="none" stroke="rgba(255,255,255,.06)" stroke-width="9"/>
  <g fill="none" stroke-width="9" stroke-linecap="round" transform="rotate(-90 60 60)">
    <circle cx="60" cy="60" r="48" stroke="#5ee0a8" stroke-dasharray="118 302" stroke-dashoffset="0"/>
    <circle cx="60" cy="60" r="48" stroke="#6aa8ff" stroke-dasharray="64 302" stroke-dashoffset="-126"/>
    <circle cx="60" cy="60" r="48" stroke="#b98cff" stroke-dasharray="44 302" stroke-dashoffset="-198"/>
    <circle cx="60" cy="60" r="48" stroke="#ffc46b" stroke-dasharray="36 302" stroke-dashoffset="-250"/>
  </g>
  <text x="60" y="58" text-anchor="middle" font-size="19" font-weight="800" fill="#f4f6fb">{offers}</text>
  <text x="60" y="74" text-anchor="middle" font-size="8.5" fill="#aab2c3">{offers_label}</text>
</svg>
<div class="in">
  <img class="logo" src="{logo}" alt="FreeAll">
  <h1>{headline}</h1>
  <div class="sub">{sub}</div>
</div>
<div class="pill">{pill}</div>
</div></body></html>"""


def banners(font_dir: Path | None) -> list[Path]:
    from playwright.sync_api import sync_playwright

    t = catalog_totals()
    once, monthly = rounded(t["once"], 100), rounded(t["monthly"], 10)
    copy = {
        "en": {
            "h1": 44,
            "ls": "-.03em",
            "headline": f'<span class="g">~${monthly}/month</span> of free AI &amp; cloud credits, claimed by your agent.',
            "sub": f"<b>+ ~${once:,}</b> in one-time credits · estimates from the catalog",
            "offers_label": "curated offers",
            "pill": "Sign-ups · daily check-ins · a morning report",
        },
        "zh": {
            "h1": 42,
            "ls": "-.01em",
            "headline": f'每月白拿约 <span class="g">${monthly}</span> 的 AI 与云<br>免费额度，Agent 替你领。',
            "sub": f"<b>另有约 ${once:,}</b> 一次性额度 · 按目录估算",
            "offers_label": "项精选福利",
            "pill": "注册 · 每日签到 · 每天一份日报",
        },
    }
    out: list[Path] = []
    with sync_playwright() as p:
        browser = p.chromium.launch()
        for lang, c in copy.items():
            page = browser.new_page(viewport={"width": 1000, "height": 380}, device_scale_factor=2)
            html = BANNER.format(
                faces=_font_faces(font_dir), logo=(DOCS / "logo.svg").as_uri(), offers=t["offers"], **c
            )
            with tempfile.NamedTemporaryFile("w", suffix=".html", delete=False, encoding="utf-8") as f:
                f.write(html)
            page.goto(Path(f.name).as_uri())
            page.wait_for_timeout(300)
            dest = DOCS / ("banner.png" if lang == "en" else "banner.zh.png")
            page.screenshot(path=str(dest), omit_background=True, full_page=True)
            out.append(dest)
            page.close()
        browser.close()
    return out


def _box(page, selector: str, index: int = 0) -> list[float]:
    """[x, y, width, height] of the index-th match, in page coordinates."""
    return page.evaluate(
        "([s, i]) => { const b = document.querySelectorAll(s)[i].getBoundingClientRect();"
        " return [b.x, b.y + scrollY, b.width, b.height]; }",
        [selector, index],
    )


def screenshots() -> list[Path]:
    from playwright.sync_api import sync_playwright

    SHOTS.mkdir(parents=True, exist_ok=True)
    cfg, state = report.demo()
    out: list[Path] = []
    with sync_playwright() as p:
        browser = p.chromium.launch()
        for lang in ("en", "zh"):
            ctx = report.build_context(cfg, state, now=report.DEMO_NOW, generated=report.DEMO_NOW)
            ctx["lang"] = lang
            sfx = "" if lang == "en" else ".zh"
            with tempfile.TemporaryDirectory() as tmp:
                html = report.write(ctx, Path(tmp) / "report.html")
                page = browser.new_page(
                    viewport={"width": 1440, "height": 900}, device_scale_factor=1, reduced_motion="reduce"
                )
                page.goto(html.resolve().as_uri())
                page.wait_for_timeout(600)
                pad = 28
                tiles = _box(page, ".tiles")
                clips = {
                    "report-hero": (96, 0, 1248, tiles[1] + tiles[3] + pad),
                }
                for name, sel, end in (
                    ("report-checkins", "#today", None),
                    ("report-holdings", "#holdings", ("#holdings details.h", 2)),
                    ("report-timeline", "#history", None),
                ):
                    x, _, w, _ = _box(page, sel)
                    top = _box(page, f"{sel} .kicker")[1] - pad  # skip the section's top margin
                    last = _box(page, *end) if end else _box(page, sel)
                    bottom = last[1] + last[3] + (0 if end else pad)  # a cut table ends on a row line
                    clips[name] = (x - pad, top, w + 2 * pad, bottom - top)
                for name, (x, y, w, h) in clips.items():
                    dest = SHOTS / f"{name}{sfx}.png"
                    page.screenshot(path=str(dest), full_page=True, clip={"x": x, "y": y, "width": w, "height": h})
                    out.append(dest)
                page.close()
                mobile = browser.new_page(
                    viewport={"width": 390, "height": 844}, device_scale_factor=2, reduced_motion="reduce"
                )
                mobile.goto(html.resolve().as_uri())
                mobile.wait_for_timeout(600)
                dest = SHOTS / f"report-mobile{sfx}.png"
                card = _box(mobile, ".t-gain")
                mobile.screenshot(
                    path=str(dest),
                    full_page=True,
                    clip={"x": 0, "y": 0, "width": 390, "height": card[1] + card[3] + 18},
                )
                out.append(dest)
                mobile.close()
        browser.close()
    return out


def optimize(paths: list[Path]) -> None:
    if not shutil.which("optipng"):
        print("optipng not found; PNGs left unoptimized")
        return
    subprocess.run(["optipng", "-quiet", "-o2", "-strip", "all", *map(str, paths)], check=True)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--font-dir", type=Path, help="Directory holding Inter / NotoSansSC .ttf files for the banner.")
    ap.add_argument("--only", choices=["banner", "screenshots"], help="Regenerate just one kind of image.")
    args = ap.parse_args()
    made: list[Path] = []
    if args.only != "screenshots":
        made += banners(args.font_dir)
    if args.only != "banner":
        made += screenshots()
    optimize(made)
    for p in made:
        print(f"{p.relative_to(ROOT)}  {p.stat().st_size // 1024} KB")


if __name__ == "__main__":
    main()
