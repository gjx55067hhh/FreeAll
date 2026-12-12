import datetime as dt
import json

import httpx

from freeall import adapters
from freeall import catalog as cat
from freeall.adapters.dreamina import parse_countdown
from freeall.adapters.openrouter import OpenRouter
from freeall.core import config as cfgmod
from freeall.core import runner
from freeall.core import state as st
from freeall.core.credentials import CredentialStore
from freeall.core.human import HumanGate


def _ctx(offer_id, **kw):
    return adapters.Context(offer=cat.get(offer_id), config=cfgmod.load(), human=HumanGate(False), **kw)


def test_registry_has_dedicated_and_stub():
    assert adapters.get(cat.get("pixai")).kind == "browser"
    assert adapters.get(cat.get("openrouter-free")).kind == "api"
    stub = adapters.get(cat.get("oracle-always-free"))
    assert stub.kind == "stub" and stub.id == "oracle-always-free"


def test_browser_adapters_declare_unverified_selectors():
    for cid in ("pixai", "genspark", "pixverse", "dreamina"):
        a = adapters.get(cat.get(cid))
        assert a.selectors_verified is False
        assert a.home_url.startswith("https://")


def test_forbidden_tos_is_sop_only():
    offer = cat.get("altare")
    assert offer.tos == "forbidden"
    res = adapters.guarded("checkin", adapters.get(offer), _ctx("altare"))
    assert res.status == "reminder" and "forbids automation" in res.message


def test_dry_run_never_touches_sites():
    res = adapters.guarded("checkin", adapters.get(cat.get("pixai")), _ctx("pixai", dry_run=True))
    assert res.status == "skipped"


def test_stub_checkin_semantics():
    assert adapters.guarded("checkin", adapters.get(cat.get("kling")), _ctx("kling")).status == "reminder"
    assert (
        adapters.guarded("checkin", adapters.get(cat.get("deepgram-200")), _ctx("deepgram-200")).status
        == "not_supported"
    )


def test_dreamina_countdown_parser():
    assert parse_countdown("Next claim in 04:42") == dt.timedelta(hours=4, minutes=42)
    assert parse_countdown("03:05:09") == dt.timedelta(hours=3, minutes=5, seconds=9)
    assert parse_countdown("no timer") is None


def test_openrouter_balance_via_official_api():
    def handler(req: httpx.Request):
        assert req.headers["Authorization"] == "Bearer sk-or-test"
        return httpx.Response(
            200, json={"data": {"usage": 0.5, "limit": 10, "limit_remaining": 9.5, "is_free_tier": True}}
        )

    store = CredentialStore()
    store.set("openrouter-free", "api_key", "sk-or-test")
    a = OpenRouter(client=httpx.Client(transport=httpx.MockTransport(handler)))
    res = a.balance(_ctx("openrouter-free", credentials=store))
    assert res.status == "ok" and res.balance == 9.5 and res.data["is_free_tier"] is True


def test_openrouter_bad_key_is_login_expired():
    store = CredentialStore()
    store.set("openrouter-free", "api_key", "bad")
    a = OpenRouter(client=httpx.Client(transport=httpx.MockTransport(lambda r: httpx.Response(401))))
    res = adapters.guarded("balance", a, _ctx("openrouter-free", credentials=store))
    assert res.status == "login_expired"


def test_runner_records_and_isolates_crashes(monkeypatch):
    class Boom(adapters.Adapter):
        id, kind = "boom", "stub"

        def checkin(self, ctx):
            raise RuntimeError("selector exploded")

    monkeypatch.setattr(adapters, "get", lambda offer: Boom())
    cfg = cfgmod.load()
    cfg["channels"] = {"pixai": {"enabled": True}, "genspark": {"enabled": True}}
    results = runner.checkin(None, cfg, HumanGate(False))
    assert [r["status"] for r in results] == ["failed", "failed"]
    assert "selector exploded" in results[0]["message"]
    assert len(st.load()["runs"]) == 2
    json.dumps(results)
