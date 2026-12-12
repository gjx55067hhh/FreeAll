import datetime as dt
from pathlib import Path

import yaml

from freeall import catalog as cat

ROOT = Path(__file__).resolve().parents[1]


def test_catalog_is_valid():
    rep = cat.validate()
    assert rep.ok, "\n".join(rep.errors)


def test_catalog_size_and_categories():
    offers = cat.load()
    assert len(offers) >= 40
    assert {o.category for o in offers} == set(cat.CATEGORIES)
    assert all(o.tier in {"S", "A", "B"} for o in offers)


def test_every_offer_has_an_https_official_source_and_sop():
    for o in cat.load():
        assert o.source_url.startswith("https://")
        assert (ROOT / "sop" / f"{o.id}.md").is_file()


def test_validator_catches_bad_offer(tmp_path):
    good = yaml.safe_load((ROOT / "catalog" / "deepgram-200.yaml").read_text(encoding="utf-8"))
    schema_text = (ROOT / "catalog" / "schema.json").read_text(encoding="utf-8")
    (tmp_path / "schema.json").write_text(schema_text, encoding="utf-8")
    bad = dict(good, id="wrong-name", tier="Z", url="http://insecure.example")
    (tmp_path / "deepgram-200.yaml").write_text(yaml.safe_dump(bad, allow_unicode=True), encoding="utf-8")
    rep = cat.validate(tmp_path, ROOT / "sop")
    text = "\n".join(rep.errors)
    assert "must match file name" in text
    assert "tier" in text and "url" in text


def _o(**kw):
    base = {
        "id": "x-offer",
        "category": "evergreen",
        "tier": "A",
        "requirements": ["email"],
        "regions": ["global"],
        "expires": None,
        "status": "active",
    }
    base.update(kw)
    return cat.Offer(base)


def test_eligibility_filters():
    today = dt.date(2026, 12, 12)
    offers = [
        _o(id="ok-one"),
        _o(id="needs-card", requirements=["email", "card"]),
        _o(id="not-in-cn", not_available_in=["CN"]),
        _o(id="cn-only", regions=["CN"]),
        _o(id="expired", expires="2026-12-01"),
        _o(id="tier-b", tier="B"),
    ]
    ids = {o.id for o in cat.eligible(offers, "CN", ["email"], "A", today)}
    assert ids == {"ok-one", "cn-only"}
    ids = {o.id for o in cat.eligible(offers, "US", ["email", "card"], "B", today)}
    assert ids == {"ok-one", "needs-card", "not-in-cn", "tier-b"}


def test_readme_tables_are_in_sync():
    offers = cat.load()
    for name, lang in (("README.md", "en"), ("README.zh.md", "zh")):
        text = (ROOT / name).read_text(encoding="utf-8")
        block = text.split(cat.START, 1)[1].split(cat.END, 1)[0].strip()
        assert block == cat.readme_table(offers, lang).strip(), f"run `freeall catalog readme` ({name})"


def test_value_tier_and_unit_value():
    from freeall import catalog as cat

    assert cat.value_tier({"once": 15}) == "B" and cat.value_tier({"once": 100}) == "A"
    assert cat.value_tier({"monthly": 50}) == "S" and cat.value_tier({"monthly": 1}) is None
    pixai = cat.get("pixai")
    assert cat.usd_per_unit(pixai, "Credits") and cat.usd_per_unit(pixai, "Bolts") is None
    assert cat.usd_per_unit(cat.get("kling"), "credits") is None


def test_validator_rejects_tier_above_value(tmp_path):
    import shutil

    import yaml

    from freeall import catalog as cat

    src = cat.get("kiro-pro-trial").path
    data = yaml.safe_load(src.read_text(encoding="utf-8"))
    data["tier"] = "S"
    (tmp_path / "kiro-pro-trial.yaml").write_text(yaml.safe_dump(data), encoding="utf-8")
    sops = tmp_path / "sop"
    sops.mkdir()
    shutil.copy(src.parent.parent / "sop" / "kiro-pro-trial.md", sops / "kiro-pro-trial.md")
    rep = cat.validate(tmp_path, sops)
    assert any("above what value_usd earns" in e for e in rep.errors)
