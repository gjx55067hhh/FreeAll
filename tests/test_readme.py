"""The README's headline numbers stay true to the catalog, and every image it shows exists."""

from __future__ import annotations

import re
from pathlib import Path

import pytest

from freeall import catalog as cat

ROOT = Path(__file__).resolve().parents[1]
READMES = ("README.md", "README.zh.md")


def _totals() -> dict[str, float]:
    offers = [o for o in cat.load(local=False) if not o.is_expired()]
    return {
        "offers": len(offers),
        "groups": len({o.group for o in offers}),
        "once": sum(o.value_once for o in offers),
        "monthly": sum(o.value_monthly for o in offers),
    }


def _close(claimed: float, actual: float) -> bool:
    # "about" figures: rounded, and allowed to lag the catalog by 10% until someone refreshes the hero
    return abs(claimed - actual) <= 0.10 * actual


@pytest.mark.parametrize("name", READMES)
def test_headline_figures_match_the_catalog(name):
    text = (ROOT / name).read_text(encoding="utf-8")
    t = _totals()
    once = [float(m.replace(",", "")) for m in re.findall(r"\$([\d,]{4,})(?![\d,])", text.split(cat.START)[0])]
    monthly = re.findall(r"\$(\d{3})(?:\s*/\s*month|/month| 的| \|)", text.split(cat.START)[0])
    zh_monthly = re.findall(r"每月约 \$?(\d{3})", text)
    assert once, f"{name}: no one-time total in the hero"
    assert all(_close(v, t["once"]) for v in once), (name, once, t["once"])
    found = [float(v) for v in monthly + zh_monthly]
    assert found, f"{name}: no monthly total in the hero"
    assert all(_close(v, t["monthly"]) for v in found), (name, found, t["monthly"])
    strip = re.search(r"\|\s*(\d+)(?: 项)?\s*\|\s*(\d+)(?: 类)?\s*\|\n\|:---", text)
    assert strip, f"{name}: value strip missing"
    assert int(strip.group(1)) == t["offers"] and int(strip.group(2)) == t["groups"]


@pytest.mark.parametrize("name", READMES)
def test_no_cash_or_per_day_claims(name):
    text = (ROOT / name).read_text(encoding="utf-8").split(cat.START)[0].lower()
    for bad in (r"\bearn", "make money", "赚", "每天白拿"):
        assert not re.search(bad, text), f"{name}: copy says {bad!r}; these are credits and quotas, not income"
    per_day = re.search(r"\$[\d,.]+\s*(?:/\s*day|per day|a day)|每天约?\s*\$|每日约?\s*\$", text)
    assert not per_day, f"{name}: no per-day dollar claims ({per_day.group(0) if per_day else ''})"


@pytest.mark.parametrize("name", READMES)
def test_readme_images_exist(name):
    text = (ROOT / name).read_text(encoding="utf-8")
    srcs = re.findall(r'<img src="([^"]+)"', text) + re.findall(r"!\[[^\]]*\]\((?!https?://)([^)]+)\)", text)
    assert srcs
    for src in srcs:
        assert (ROOT / src).is_file(), f"{name}: {src} is missing"
    assert "demo.svg" not in text and "GIF" not in text
