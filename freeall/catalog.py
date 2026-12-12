"""Catalog loading, validation, eligibility filtering and README table generation."""

from __future__ import annotations

import datetime as dt
import json
from collections.abc import Iterable
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml
from jsonschema import Draft202012Validator, FormatChecker

from . import paths
from .core import clock

CATEGORIES = ("one-time", "daily-checkin", "evergreen")
CATEGORY_LABEL = {
    "one-time": ("One-time claims", "一次性领取"),
    "daily-checkin": ("Daily check-ins", "每日签到"),
    "evergreen": ("Evergreen free tiers", "长期免费额度"),
}
REQUIREMENTS = ("email", "phone", "card", "id", "github", "google", "desktop-app", "application")
HUMAN_ONLY = {"phone", "card", "id"}  # never automated
TIER_ORDER = {"S": 0, "A": 1, "B": 2}


@dataclass
class Offer:
    data: dict[str, Any]
    path: Path | None = None
    local: bool = False  # from the user's own FREEALL_HOME/catalog, not the public catalog

    def __getattr__(self, key: str) -> Any:  # convenient read access: offer.name
        try:
            return self.data[key]
        except KeyError as e:
            raise AttributeError(key) from e

    @property
    def expires_date(self) -> dt.date | None:
        e = self.data.get("expires")
        return dt.date.fromisoformat(e) if e else None

    @property
    def tos(self) -> str:
        return self.data.get("automation", {}).get("tos", "unknown")

    @property
    def adapter_name(self) -> str:
        return self.data.get("automation", {}).get("adapter") or "stub"

    def is_expired(self, today: dt.date | None = None) -> bool:
        today = today or clock.today()
        exp = self.expires_date
        return self.data.get("status") in {"expired", "dead"} or (exp is not None and exp < today)

    def days_left(self, today: dt.date | None = None) -> int | None:
        exp = self.expires_date
        return None if exp is None else (exp - (today or clock.today())).days

    def value_label(self) -> str:
        v = self.data.get("value_usd") or {}
        approx = "≈" if v.get("estimate") else ""
        if "monthly" in v:
            return f"{approx}${v['monthly']:g}/mo"
        if "once" in v:
            return f"{approx}${v['once']:g}"
        return "—"


@dataclass
class ValidationReport:
    errors: list[str] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        return not self.errors


def schema() -> dict[str, Any]:
    return json.loads((paths.catalog_dir() / "schema.json").read_text(encoding="utf-8"))


def _files(directory: Path | None = None) -> list[Path]:
    return sorted((directory or paths.catalog_dir()).glob("*.yaml"))


def load(directory: Path | None = None, include_inactive: bool = True, local: bool = True) -> list[Offer]:
    """Public catalog plus, when `directory` is not given, the user's local offers (see paths.local_catalog_dir).

    A local offer may not reuse a public id; such files are ignored (`freeall catalog validate --local` says why).
    """
    offers: list[Offer] = []
    seen: set[str] = set()
    sources = [directory or paths.catalog_dir()]
    if directory is None and local:
        extra = paths.local_catalog_dir()
        if extra is not None:
            sources.append(extra)
    for i, src in enumerate(sources):
        for f in _files(src):
            data = yaml.safe_load(f.read_text(encoding="utf-8"))
            if not isinstance(data, dict) or "id" not in data or data["id"] in seen:
                continue
            seen.add(data["id"])
            o = Offer(data, f, local=i > 0)
            if include_inactive or o.status == "active":
                offers.append(o)
    return sorted(offers, key=lambda o: (CATEGORIES.index(o.category), TIER_ORDER[o.tier], o.id))


def get(offer_id: str, directory: Path | None = None) -> Offer:
    for o in load(directory):
        if o.id == offer_id:
            return o
    raise KeyError(f"unknown offer '{offer_id}' (see `freeall list`)")


def validate(directory: Path | None = None, sop_directory: Path | None = None, local: bool = False) -> ValidationReport:
    """Schema + cross-field rules. Used by tests, CI and `freeall catalog validate`.

    local=True checks the user's own offers instead: same schema, no SOP or value rule, and ids must not
    collide with the public catalog.
    """
    rep = ValidationReport()
    validator = Draft202012Validator(schema(), format_checker=FormatChecker())
    seen: set[str] = set()
    public_ids: set[str] = set()
    if local:
        public_ids = {o.id for o in load(paths.catalog_dir())}
        directory = directory or paths.local_catalog_dir()
        if directory is None:
            return rep
    sops = sop_directory or paths.sop_dir()
    for f in _files(directory):
        try:
            data = yaml.safe_load(f.read_text(encoding="utf-8"))
        except yaml.YAMLError as e:
            rep.errors.append(f"{f.name}: invalid YAML: {e}")
            continue
        for err in validator.iter_errors(data):
            loc = "/".join(str(p) for p in err.path) or "<root>"
            rep.errors.append(f"{f.name}: {loc}: {err.message}")
        if not isinstance(data, dict) or "id" not in data:
            continue
        oid = data["id"]
        if f.stem != oid:
            rep.errors.append(f"{f.name}: id '{oid}' must match file name")
        if oid in seen:
            rep.errors.append(f"{f.name}: duplicate id '{oid}'")
        if oid in public_ids:
            rep.errors.append(f"{f.name}: id '{oid}' is already in the public catalog; track it there instead")
        seen.add(oid)
        if data.get("category") == "daily-checkin" and "checkin" not in data:
            rep.errors.append(f"{f.name}: daily-checkin offers need a 'checkin' block")
        if data.get("checkin", {}).get("cadence") == "cooldown" and not data["checkin"].get("cooldown_hours"):
            rep.errors.append(f"{f.name}: cadence 'cooldown' needs cooldown_hours")
        if local:
            continue
        if not (sops / f"{oid}.md").is_file():
            rep.errors.append(f"{f.name}: missing SOP sop/{oid}.md")
        if not data.get("value_usd") and data.get("tier") in {"S", "A"}:
            rep.errors.append(f"{f.name}: tier {data.get('tier')} needs value_usd to justify it")
    return rep


def eligible(
    offers: Iterable[Offer],
    region: str | None,
    accepted: Iterable[str],
    min_tier: str = "B",
    today: dt.date | None = None,
) -> list[Offer]:
    """Offers this user can actually take: requirements accepted, region allowed, not expired."""
    acc = set(accepted)
    out = []
    for o in offers:
        if o.is_expired(today):
            continue
        if TIER_ORDER[o.tier] > TIER_ORDER[min_tier]:
            continue
        if not set(o.requirements) <= acc:
            continue
        if region:
            if region in o.data.get("not_available_in", []):
                continue
            regs = o.regions
            if "global" not in regs and region not in regs:
                continue
        out.append(o)
    return out


# ---------------- README table ----------------
START, END = "<!-- CATALOG:START -->", "<!-- CATALOG:END -->"
REQ_ICON = {
    "email": "✉️",
    "phone": "📱",
    "card": "💳",
    "id": "🪪",
    "github": "🐙",
    "google": "G",
    "desktop-app": "🖥️",
    "application": "📝",
}


def readme_table(offers: list[Offer], lang: str = "en") -> str:
    zh = lang == "zh"
    active = [o for o in offers if not o.is_expired()]
    lines: list[str] = []
    counts = {c: sum(1 for o in active if o.category == c) for c in CATEGORIES}
    summary = " · ".join(f"{CATEGORY_LABEL[c][1 if zh else 0]}: **{counts[c]}**" for c in CATEGORIES)
    lines.append(
        (f"当前收录 **{len(active)}** 项有效福利 — " if zh else f"**{len(active)}** active offers — ") + summary
    )
    lines.append("")
    for c in CATEGORIES:
        rows = [o for o in active if o.category == c]
        if not rows:
            continue
        lines.append(f"### {CATEGORY_LABEL[c][1 if zh else 0]}")
        lines.append("")
        if zh:
            lines.append("| 级 | 产品 | 是什么 | 送什么 | 价值 | 需要 | 截止 | 核实 |")
        else:
            lines.append("| Tier | Product | What it is | Offer | Value | Needs | Ends | Verified |")
        lines.append("|---|---|---|---|---|---|---|---|")
        for o in rows:
            needs = " ".join(REQ_ICON[r] for r in o.requirements)
            what = o.what_zh if zh else o.what
            offer = o.offer_zh if zh else o.offer
            ends = o.expires or "—"
            name = f"[{o.name}]({o.data.get('claim_url') or o.url})"
            if o.tos == "forbidden":
                name += " ⚠️"
            lines.append(
                f"| {o.tier} | {name} | {what} | {offer} | {o.value_label()} | {needs} | {ends} | {o.verified} |"
            )
        lines.append("")
    legend = (
        (
            "图例：✉️ 邮箱 · 📱 手机 · 💳 银行卡 · 🪪 实名 · 🐙 GitHub · G 谷歌账号 · 🖥️ 桌面端 · 📝 需审核 · "
            "⚠️ 该站条款禁止自动化，仅提供 SOP。表格由 `freeall catalog readme` 自动生成。"
        )
        if zh
        else (
            "Legend: ✉️ email · 📱 phone · 💳 card · 🪪 real-name ID · 🐙 GitHub · G Google account · 🖥️ desktop app · "
            "📝 reviewed application · ⚠️ site forbids automation (SOP only). Generated by `freeall catalog readme`."
        )
    )
    lines.append(legend)
    return "\n".join(lines)


def inject_table(readme: Path, table: str) -> bool:
    text = readme.read_text(encoding="utf-8")
    if START not in text or END not in text:
        raise ValueError(f"{readme} lacks {START}/{END} markers")
    head, rest = text.split(START, 1)
    _, tail = rest.split(END, 1)
    new = f"{head}{START}\n{table}\n{END}{tail}"
    if new != text:
        readme.write_text(new, encoding="utf-8")
        return True
    return False


def save(offer: Offer) -> None:
    assert offer.path is not None
    offer.path.write_text(yaml.safe_dump(offer.data, sort_keys=False, allow_unicode=True, width=200), encoding="utf-8")
