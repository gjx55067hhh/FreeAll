"""Rendered-layout checks for the HTML report: overlapping text, horizontal overflow, low contrast.

Text overlap is measured on the text itself, not on element boxes: every visible text node's line boxes
(Range.getClientRects), clipped by every ancestor that clips its overflow, are compared pairwise. Two lines
from different text nodes that intersect are an overlap. This catches text that spills out of a box onto
other text (e.g. a line-clamp without overflow:hidden), which element-box checks miss.

Usage as a script:  python tests/layout_check.py report.html [--widths 390,768,1024,1280,1440] [--motion]
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

WIDTHS = (390, 768, 1024, 1280, 1440)

JS = r"""
() => {
  const vw = document.documentElement.clientWidth;
  const out = {scrollWidth: document.documentElement.scrollWidth, viewport: vw, overlaps: [], lowContrast: [], texts: 0};
  const clipCache = new Map();
  function clipOf(el) {            // the box that clips el's content (intersection of clipping ancestors)
    if (clipCache.has(el)) return clipCache.get(el);
    let box = {l: -1e9, t: -1e9, r: 1e9, b: 1e9};
    for (let a = el; a && a !== document.documentElement; a = a.parentElement) {
      const cs = getComputedStyle(a);
      if (cs.overflowX !== 'visible' || cs.overflowY !== 'visible' || cs.contain.includes('paint')) {
        const r = a.getBoundingClientRect();
        if (cs.overflowX !== 'visible') { box.l = Math.max(box.l, r.left); box.r = Math.min(box.r, r.right); }
        if (cs.overflowY !== 'visible') { box.t = Math.max(box.t, r.top); box.b = Math.min(box.b, r.bottom); }
      }
    }
    clipCache.set(el, box);
    return box;
  }
  function visible(el) {
    for (let a = el; a; a = a.parentElement) {
      const cs = getComputedStyle(a);
      if (cs.display === 'none' || cs.visibility === 'hidden' || parseFloat(cs.opacity) === 0) return false;
      // the body of a closed <details> is not drawn (Chromium still reports boxes for it)
      if (a.tagName === 'DETAILS' && !a.open && !el.closest('summary')) return false;
    }
    return true;
  }
  const lines = [];
  const walker = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
  let n, id = 0;
  while ((n = walker.nextNode())) {
    if (!n.textContent.trim()) continue;
    const el = n.parentElement;
    if (!el || ['SCRIPT', 'STYLE', 'TITLE', 'OPTION'].includes(el.tagName) || !visible(el)) continue;
    const clip = clipOf(el);
    const range = document.createRange();
    range.selectNodeContents(n);
    const k = id++;
    out.texts++;
    for (const r of range.getClientRects()) {
      if (r.width < 1 || r.height < 1) continue;
      // glyphs sit in the middle of the line box: shave 18% off top and bottom so tight line-heights
      // (big headlines) don't count as overlaps, while text drawn onto other text still does
      const pad = r.height * 0.18;
      const b = {l: Math.max(r.left, clip.l), r: Math.min(r.right, clip.r), t: Math.max(r.top + pad, clip.t), b: Math.min(r.bottom - pad, clip.b)};
      if (b.r - b.l < 1 || b.b - b.t < 1) continue;   // clipped away: not drawn
      lines.push({k, b, text: n.textContent.trim().slice(0, 40)});
    }
    // contrast of body text against the nearest opaque-ish background (gradient text is skipped)
    const cs = getComputedStyle(el);
    if (cs.webkitBackgroundClip === 'text' || cs.backgroundClip === 'text') continue;
    const fs = parseFloat(cs.fontSize);
    const rgb = s => (s.match(/[\d.]+/g) || []).map(Number);
    const fg = rgb(cs.color);
    let bg = null, painted = false;
    for (let a = el; a; a = a.parentElement) {
      const acs = getComputedStyle(a);
      if (acs.backgroundImage && acs.backgroundImage !== 'none' && a !== document.body) { painted = true; break; }  // gradient fill: not measurable here
      const c = rgb(acs.backgroundColor);
      if (c.length >= 3 && (c.length === 3 || c[3] > 0.5)) { bg = c; break; }
    }
    if (painted) continue;
    bg = bg || [6, 7, 9];
    const lum = c => { const v = c.slice(0, 3).map(x => { x /= 255; return x <= 0.03928 ? x / 12.92 : Math.pow((x + 0.055) / 1.055, 2.4); }); return 0.2126 * v[0] + 0.7152 * v[1] + 0.0722 * v[2]; };
    const a = fg.length > 3 ? fg[3] : 1;
    const mix = fg.slice(0, 3).map((x, i) => x * a + bg[i] * (1 - a));
    const L1 = lum(mix), L2 = lum(bg);
    const ratio = (Math.max(L1, L2) + 0.05) / (Math.min(L1, L2) + 0.05);
    const large = fs >= 24 || (fs >= 18.66 && parseInt(cs.fontWeight) >= 700);
    if (ratio < (large ? 3 : 4.5)) out.lowContrast.push({text: n.textContent.trim().slice(0, 40), ratio: Math.round(ratio * 100) / 100});
  }
  // pairwise intersection, bucketed by 100px bands
  const bands = new Map();
  lines.forEach((ln, i) => { for (let y = Math.floor(ln.b.t / 100); y <= Math.floor(ln.b.b / 100); y++) { if (!bands.has(y)) bands.set(y, []); bands.get(y).push(i); } });
  const seen = new Set();
  for (const idx of bands.values()) {
    for (let x = 0; x < idx.length; x++) for (let y = x + 1; y < idx.length; y++) {
      const A = lines[idx[x]], B = lines[idx[y]];
      if (A.k === B.k) continue;
      const w = Math.min(A.b.r, B.b.r) - Math.max(A.b.l, B.b.l), h = Math.min(A.b.b, B.b.b) - Math.max(A.b.t, B.b.t);
      if (w > 2 && h > 2) {
        const key = A.k < B.k ? A.k + ':' + B.k : B.k + ':' + A.k;
        if (seen.has(key)) continue;
        seen.add(key);
        out.overlaps.push({a: A.text, b: B.text, at: [Math.round(Math.max(A.b.l, B.b.l)), Math.round(Math.max(A.b.t, B.b.t) + window.scrollY)], w: Math.round(w), h: Math.round(h)});
      }
    }
  }
  return out;
}
"""


def check_page(page: Any) -> dict[str, Any]:
    return page.evaluate(JS)


def check_file(html: Path, widths: tuple[int, ...] = WIDTHS, motion: bool = False) -> dict[int, dict[str, Any]]:
    """Render `html` at each width (reduced motion unless `motion`) and return the findings per width."""
    from playwright.sync_api import sync_playwright

    out: dict[int, dict[str, Any]] = {}
    with sync_playwright() as p:
        b = p.chromium.launch()
        try:
            for w in widths:
                mobile = w < 700
                pg = b.new_page(
                    viewport={"width": w, "height": 900},
                    is_mobile=mobile,
                    has_touch=mobile,
                    reduced_motion="no-preference" if motion else "reduce",
                )
                pg.goto(html.resolve().as_uri())
                if motion:  # let every section reveal and every count-up finish
                    pg.evaluate("document.querySelectorAll('.reveal').forEach(e=>e.classList.add('in'))")
                    pg.wait_for_timeout(1600)
                else:
                    pg.wait_for_timeout(200)
                out[w] = check_page(pg)
                pg.close()
        finally:
            b.close()
    return out


def problems(res: dict[str, Any]) -> list[str]:
    msgs = []
    if res["scrollWidth"] > res["viewport"]:
        msgs.append(f"horizontal overflow: scrollWidth {res['scrollWidth']} > {res['viewport']}")
    msgs += [f"text overlap: {o['a']!r} x {o['b']!r} at {o['at']} ({o['w']}x{o['h']}px)" for o in res["overlaps"]]
    msgs += [f"low contrast {c['ratio']}: {c['text']!r}" for c in res["lowContrast"]]
    return msgs


def main(argv: list[str]) -> int:
    html = Path(argv[0])
    widths = WIDTHS
    if "--widths" in argv:
        widths = tuple(int(x) for x in argv[argv.index("--widths") + 1].split(","))
    res = check_file(html, widths, motion="--motion" in argv)
    bad = 0
    for w, r in res.items():
        p = problems(r)
        bad += len(p)
        print(json.dumps({"width": w, "texts": r["texts"], "problems": p}, ensure_ascii=False))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
