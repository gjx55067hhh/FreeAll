"""Catalog link-check: mark expired and dead offers. Run daily in CI (see .github/workflows/catalog.yml)."""

from __future__ import annotations

import datetime as dt
from concurrent.futures import ThreadPoolExecutor

import httpx

from . import catalog as cat
from .core import clock

UA = "Mozilla/5.0 (compatible; FreeAll-linkcheck/0.1; +https://github.com/gjx55067hhh/FreeAll)"
DEAD_CODES = {404, 410}
# 401/403/429/5xx usually mean bot protection or a blip, not a dead offer.


def check_url(client: httpx.Client, url: str) -> tuple[str, str]:
    try:
        r = client.get(url)
    except httpx.HTTPError as e:
        return url, f"error:{type(e).__name__}"
    if r.status_code in DEAD_CODES:
        return url, f"dead:{r.status_code}"
    return url, f"ok:{r.status_code}"


def run(today: dt.date | None = None, write: bool = True, client: httpx.Client | None = None) -> list[dict]:
    today = today or clock.today()
    offers = cat.load(local=False)
    client = client or httpx.Client(follow_redirects=True, timeout=20, headers={"User-Agent": UA})
    urls = sorted({o.source_url for o in offers} | {o.url for o in offers})
    with ThreadPoolExecutor(8) as ex:
        res = dict(ex.map(lambda u: check_url(client, u), urls))
    changes = []
    for o in offers:
        new_status = o.status
        reason = ""
        if o.expires_date and o.expires_date < today and o.status == "active":
            new_status, reason = "expired", f"expired {o.expires}"
        elif res.get(o.source_url, "").startswith("dead") and res.get(o.url, "").startswith("dead"):
            new_status, reason = "dead", f"source {res[o.source_url]}, url {res[o.url]}"
        if new_status != o.status:
            changes.append({"id": o.id, "from": o.status, "to": new_status, "reason": reason})
            o.data["status"] = new_status
            o.data["last_checked"] = today.isoformat()
            if write:
                cat.save(o)
    return changes
