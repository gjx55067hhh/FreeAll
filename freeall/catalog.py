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
#: product groups: (English label, Chinese label, English intro, Chinese intro)
GROUPS: dict[str, tuple[str, str, str, str]] = {
    "llm-api": (
        "LLM APIs",
        "大模型 API",
        "Call frontier and open models from your own code: chat, reasoning, long context.",
        "在自己的代码里调用前沿与开源大模型：对话、推理、长上下文。",
    ),
    "image-video": (
        "AI image & video",
        "AI 图片与视频",
        "Generate images and video clips from text or a reference picture.",
        "用文字或参考图生成图片和视频。",
    ),
    "voice-audio": (
        "Voice & audio",
        "语音与音频",
        "Speech-to-text, lifelike text-to-speech, dubbing and music generation.",
        "语音转文字、逼真配音、配音翻译与音乐生成。",
    ),
    "coding": (
        "Coding agents & app builders",
        "编程智能体与应用生成",
        "AI pair programmers and chat-to-app builders that write and ship code for you.",
        "帮你写代码、直接生成并上线应用的 AI 编程工具。",
    ),
    "agents": (
        "AI agents & assistants",
        "AI 智能体与助手",
        "General agents that research, browse, write slides and answer questions.",
        "能调研、浏览网页、做幻灯片、回答问题的通用智能体。",
    ),
    "cloud": (
        "Cloud, compute & hosting",
        "云计算、算力与托管",
        "Cloud credits, GPUs, sandboxes and always-free servers to run your projects.",
        "云平台赠金、GPU、沙箱与永久免费服务器，用来跑你的项目。",
    ),
    "dev-tools": (
        "Developer tools",
        "开发者工具",
        "IDEs, cloud dev environments and specialised developer platforms.",
        "IDE、云端开发环境和各类专业开发平台。",
    ),
    "events": (
        "Hackathon & event credits",
        "黑客松与活动福利",
        "Perks for joining online hackathons and events: licences, API credits, swag.",
        "参加线上黑客松和活动拿到的福利：授权码、API 额度等。",
    ),
    "search-data": (
        "Search & data",
        "搜索与数据",
        "Embeddings, reranking, web search and scraping APIs for retrieval and data work.",
        "向量嵌入、重排序、网页搜索与抓取 API，用于检索和数据处理。",
    ),
}
#: how often the offer gives something: (English, Chinese)
CADENCE_LABEL: dict[str, tuple[str, str]] = {
    "one-time": ("One-time", "一次性"),
    "daily": ("Daily", "每日"),
    "monthly": ("Monthly", "每月"),
    "cooldown": ("Every 24 h", "每 24 小时"),
    "evergreen": ("Evergreen", "长期免费"),
}
REQUIREMENT_LABEL: dict[str, tuple[str, str]] = {
    "email": ("Email", "邮箱"),
    "phone": ("Phone", "手机号"),
    "card": ("Card", "银行卡"),
    "id": ("ID", "实名"),
    "github": ("GitHub", "GitHub"),
    "google": ("Google", "谷歌账号"),
    "desktop-app": ("Desktop app", "桌面端"),
    "application": ("Application", "需申请"),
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
    def group(self) -> str:
        """Product group; local offers without one get a best guess from their category and tags."""
        g = self.data.get("group")
        if g in GROUPS:
            return g
        return infer_group(self.data)

    @property
    def cadence(self) -> str:
        """one-time | daily | monthly | cooldown | evergreen"""
        if self.data.get("category") == "one-time":
            return "one-time"
        if self.data.get("category") == "evergreen":
            return "evergreen"
        return self.data.get("checkin", {}).get("cadence", "daily")

    @property
    def human_steps(self) -> list[str]:
        return sorted(set(self.data.get("requirements", [])) & HUMAN_ONLY)

    @property
    def value_monthly(self) -> float:
        return float((self.data.get("value_usd") or {}).get("monthly") or 0)

    @property
    def value_once(self) -> float:
        return float((self.data.get("value_usd") or {}).get("once") or 0)

    @property
    def region_label(self) -> str:
        regs = self.data.get("regions") or ["global"]
        label = "Global" if "global" in regs else ", ".join(regs)
        na = self.data.get("not_available_in") or []
        return label + (f" (not {', '.join(na)})" if na else "")

    @property
    def region_label_zh(self) -> str:
        regs = self.data.get("regions") or ["global"]
        label = "全球" if "global" in regs else "、".join(regs)
        na = self.data.get("not_available_in") or []
        return label + (f"（不含 {'、'.join(na)}）" if na else "")

    def summary(self) -> dict[str, Any]:
        """Everything a newcomer needs to decide on one offer, as plain data."""
        return {
            "id": self.id,
            "name": self.name,
            "vendor": self.data.get("vendor"),
            "group": self.group,
            "group_label": GROUPS[self.group][0],
            "category": self.category,
            "cadence": self.cadence,
            "tier": self.tier,
            "what": self.what,
            "what_zh": self.what_zh,
            "offer": self.offer,
            "offer_zh": self.offer_zh,
            "value": self.value_label(),
            "value_zh": self.value_label("zh"),
            "value_usd": self.data.get("value_usd") or {},
            "requirements": self.requirements,
            "human_steps": self.human_steps,
            "regions": self.data.get("regions"),
            "region": self.region_label,
            "region_zh": self.region_label_zh,
            "expires": self.expires,
            "verified": self.verified,
            "url": self.data.get("claim_url") or self.url,
            "source_url": self.data.get("source_url"),
            "tos": self.tos,
            "local": self.local,
        }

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

    def value_label(self, lang: str = "en") -> str:
        v = self.data.get("value_usd") or {}
        approx = "≈" if v.get("estimate") else ""
        if "monthly" in v:
            return f"{approx}${v['monthly']:g}" + ("/月" if lang == "zh" else "/mo")
        if "once" in v:
            return f"{approx}${v['once']:g}"
        return "—"


_TAG_GROUP = (
    ({"llm", "api", "model", "inference"}, "llm-api"),
    ({"video", "image", "art"}, "image-video"),
    ({"voice", "audio", "music", "speech"}, "voice-audio"),
    ({"ide", "coding", "app-builder"}, "coding"),
    ({"cloud", "gpu", "hosting", "sandbox"}, "cloud"),
    ({"hackathon", "event"}, "events"),
    ({"search", "embedding", "scraping", "data"}, "search-data"),
)


def infer_group(data: dict[str, Any]) -> str:
    tags = set(data.get("tags") or [])
    for keys, group in _TAG_GROUP:
        if tags & keys:
            return group
    return "agents" if data.get("category") == "evergreen" else "events"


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
            try:
                data = yaml.safe_load(f.read_text(encoding="utf-8"))
            except yaml.YAMLError as e:
                from .errors import CatalogError

                first = (str(e).strip().splitlines() or ["invalid YAML"])[0]
                raise CatalogError(
                    f"{f} is not valid YAML ({first})", "Fix the file; `freeall catalog validate --local` checks it."
                ) from e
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
    from .errors import UnknownOffer

    raise UnknownOffer(f"unknown offer '{offer_id}'", "See `freeall list` for the ids.")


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
        if data.get("group") not in GROUPS:
            rep.errors.append(f"{f.name}: public offers need a 'group' ({', '.join(GROUPS)})")
        if not (sops / f"{oid}.md").is_file():
            rep.errors.append(f"{f.name}: missing SOP sop/{oid}.md")
        if not data.get("value_usd") and data.get("tier") in {"S", "A"}:
            rep.errors.append(f"{f.name}: tier {data.get('tier')} needs value_usd to justify it")
        earned = value_tier(data.get("value_usd") or {})
        tier = data.get("tier")
        if earned is None:
            rep.errors.append(f"{f.name}: value_usd is below the B bar ($3/mo or $10 one-time); it doesn't belong here")
        elif tier in TIER_ORDER and TIER_ORDER[tier] < TIER_ORDER[earned] and not data.get("tier_basis"):
            rep.errors.append(
                f"{f.name}: tier {tier} is above what value_usd earns ({earned}); re-tier it or add tier_basis "
                "(why it is category-defining)"
            )
    return rep


def value_tier(value_usd: dict[str, Any]) -> str | None:
    """The tier an offer's dollar value earns on its own (None = below the inclusion bar)."""
    m = float(value_usd.get("monthly") or 0)
    o = float(value_usd.get("once") or 0)
    if m >= 50 or o >= 200:
        return "S"
    if m >= 10 or o >= 50:
        return "A"
    if m >= 3 or o >= 10:
        return "B"
    return None


def usd_per_unit(offer: Offer | None, unit: str | None) -> float | None:
    """USD value of one `unit` of this offer's balance, when the catalog states it (else None)."""
    if offer is None:
        return None
    uv = offer.data.get("unit_value") or {}
    if not uv.get("usd") or not unit:
        return None
    return float(uv["usd"]) if str(uv.get("unit", "")).strip().lower() == unit.strip().lower() else None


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
    """Markdown tables for README.md / README.zh.md, one table per product group."""
    zh = lang == "zh"
    i = 1 if zh else 0
    active = [o for o in offers if not o.is_expired()]
    lines: list[str] = []
    counts = {c: sum(1 for o in active if o.category == c) for c in CATEGORIES}
    summary = " · ".join(f"{CATEGORY_LABEL[c][i]}: **{counts[c]}**" for c in CATEGORIES)
    lines.append(
        (f"当前收录 **{len(active)}** 项有效福利 — " if zh else f"**{len(active)}** active offers — ") + summary
    )
    lines.append("")
    for g, (en_label, zh_label, en_intro, zh_intro) in GROUPS.items():
        rows = sorted((o for o in active if o.group == g), key=lambda o: (TIER_ORDER[o.tier], o.id))
        if not rows:
            continue
        lines.append(f"### {zh_label if zh else en_label}")
        lines.append("")
        lines.append(f"_{zh_intro if zh else en_intro}_")
        lines.append("")
        if zh:
            lines.append("| 级 | 产品 | 是什么 | 送什么 | 价值 | 需要 | 频率 | 地区 | 截止 | 核实 |")
        else:
            lines.append(
                "| Tier | Product | What it is | You get | Value | Needs | Cadence | Region | Ends | Verified |"
            )
        lines.append("|---|---|---|---|---|---|---|---|---|---|")
        for o in rows:
            needs = " ".join(REQ_ICON[r] for r in o.requirements)
            what = o.what_zh if zh else o.what
            offer = o.offer_zh if zh else o.offer
            ends = o.expires or "—"
            name = f"[{o.name}]({o.data.get('claim_url') or o.url})"
            if o.tos == "forbidden":
                name += " ⚠️"
            region = o.region_label_zh if zh else o.region_label
            lines.append(
                f"| {o.tier} | {name} | {what} | {offer} | {o.value_label('zh' if zh else 'en')} | {needs} | "
                f"{CADENCE_LABEL[o.cadence][i]} | {region} | {ends} | {o.verified} |"
            )
        lines.append("")
    legend = (
        (
            "图例：✉️ 邮箱 · 📱 手机 · 💳 银行卡 · 🪪 实名 · 🐙 GitHub · G 谷歌账号 · 🖥️ 桌面端 · 📝 需审核 · "
            "⚠️ 该站条款禁止自动化，仅提供 SOP。≈ 为 FreeAll 估值。表格由 `freeall catalog readme` 自动生成。"
        )
        if zh
        else (
            "Legend: ✉️ email · 📱 phone · 💳 card · 🪪 real-name ID · 🐙 GitHub · G Google account · 🖥️ desktop app · "
            "📝 reviewed application · ⚠️ site forbids automation (SOP only). ≈ = FreeAll estimate. "
            "Generated by `freeall catalog readme`."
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
