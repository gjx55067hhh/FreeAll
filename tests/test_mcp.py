import json

from freeall.mcp.server import handle


def test_initialize_and_list_tools():
    r = handle({"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {}})
    assert r["result"]["serverInfo"]["name"] == "freeall"
    assert handle({"jsonrpc": "2.0", "method": "notifications/initialized"}) is None
    names = {t["name"] for t in handle({"jsonrpc": "2.0", "id": 2, "method": "tools/list"})["result"]["tools"]}
    assert names == {
        "doctor",
        "onboard",
        "onboard_mark",
        "schedule_propose",
        "list_offers",
        "claim",
        "checkin",
        "plan",
        "record",
        "track",
        "report",
    }


def _call(name, args, mid=10):
    r = handle({"jsonrpc": "2.0", "id": mid, "method": "tools/call", "params": {"name": name, "arguments": args}})
    return r["result"]


def test_track_record_plan_tools():
    res = _call("track", {"offer_id": "pixai", "account": "demo@example.com"})
    assert not res.get("isError"), res
    plan = json.loads(_call("plan", {})["content"][0]["text"])
    assert "pixai" in plan["due"]
    res = _call("record", {"offer_id": "pixai", "status": "ok", "gained": 10000, "balance": 20000})
    assert json.loads(res["content"][0]["text"])["status"] == "ok"
    plan = json.loads(_call("plan", {})["content"][0]["text"])
    assert "pixai" not in plan["due"]
    bad = _call("record", {"offer_id": "pixai", "status": "ok", "note": "key " + "sk-" + "d" * 24})
    assert bad.get("isError")


def test_list_offers_tool():
    r = handle(
        {
            "jsonrpc": "2.0",
            "id": 3,
            "method": "tools/call",
            "params": {"name": "list_offers", "arguments": {"category": "daily-checkin"}},
        }
    )
    offers = json.loads(r["result"]["content"][0]["text"])
    assert offers and all(o["category"] == "daily-checkin" for o in offers)


def test_unknown_tool_and_method():
    assert handle({"jsonrpc": "2.0", "id": 4, "method": "tools/call", "params": {"name": "nope"}})["error"]
    assert handle({"jsonrpc": "2.0", "id": 5, "method": "bogus"})["error"]["code"] == -32601


def test_claim_tool_returns_sop_for_stub():
    r = handle(
        {
            "jsonrpc": "2.0",
            "id": 6,
            "method": "tools/call",
            "params": {"name": "claim", "arguments": {"offer_id": "oracle-always-free"}},
        }
    )
    res = json.loads(r["result"]["content"][0]["text"])
    assert res["status"] == "reminder" and set(res["human_steps"]) == {"card", "phone"}
