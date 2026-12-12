"""Orchestrates claim / checkin / balance across channels with retry, red-line guards and state recording."""

from __future__ import annotations

import logging
from typing import Any

from .. import adapters
from .. import catalog as cat
from . import config as cfgmod
from . import scheduler
from . import state as st
from .credentials import CredentialError, CredentialStore
from .human import HumanGate
from .retry import RETRYABLE, retry

log = logging.getLogger("freeall")


def _credentials() -> CredentialStore | None:
    try:
        return CredentialStore()
    except CredentialError:
        return None


def make_context(
    offer: cat.Offer, cfg: dict[str, Any], human: HumanGate, dry_run: bool = False, headless: bool | None = None
) -> adapters.Context:
    return adapters.Context(
        offer=offer,
        config=cfg,
        human=human,
        credentials=_credentials(),
        dry_run=dry_run,
        headless=cfg["browser"].get("headless", True) if headless is None else headless,
    )


def run_action(
    action: str,
    offer: cat.Offer,
    cfg: dict[str, Any],
    state: dict[str, Any],
    human: HumanGate,
    dry_run: bool = False,
    headless: bool | None = None,
) -> dict[str, Any]:
    adapter = adapters.get(offer)
    ctx = make_context(offer, cfg, human, dry_run, headless)
    r = cfg.get("retry", {})
    try:
        res = retry(
            lambda: adapters.guarded(action, adapter, ctx),
            attempts=int(r.get("attempts", 3)),
            base=float(r.get("base_seconds", 2)),
            cap=float(r.get("max_seconds", 30)),
            on_retry=lambda n, e: log.warning("%s %s: retry %d after %s", offer.id, action, n, e),
        )
        out = res.to_dict()
    except RETRYABLE as e:
        out = {"status": "failed", "message": f"gave up after retries: {e}"}
    except Exception as e:  # an adapter bug must not stop the other channels
        log.exception("%s %s crashed", offer.id, action)
        out = {"status": "failed", "message": f"{type(e).__name__}: {e}"}
    out.setdefault("message", "")
    if adapter.kind == "browser" and not adapter.selectors_verified:
        out["unverified_selectors"] = True
    if not dry_run:
        st.record(state, offer.id, action, out)
    return {"channel": offer.id, "action": action, **out}


def checkin(
    ids: list[str] | None, cfg: dict[str, Any], human: HumanGate, due_only: bool = False, dry_run: bool = False
) -> list[dict[str, Any]]:
    offers = {o.id: o for o in cat.load()}
    state = st.load()
    targets = ids or [c for c in cfgmod.enabled_channels(cfg) if c in offers and offers[c].category == "daily-checkin"]
    results = []
    for cid in targets:
        if cid not in offers:
            results.append({"channel": cid, "action": "checkin", "status": "failed", "message": "unknown channel"})
            continue
        if due_only:
            d = scheduler.is_due(cid, offers[cid], cfg, state)
            if not d.due:
                results.append({"channel": cid, "action": "checkin", "status": "skipped", "message": d.reason})
                continue
            if offers[cid].tos == "forbidden" and st.done_today(
                state, cid, "checkin", statuses=frozenset({"reminder"})
            ):
                results.append(
                    {"channel": cid, "action": "checkin", "status": "skipped", "message": "reminder already sent today"}
                )
                continue
        results.append(run_action("checkin", offers[cid], cfg, state, human, dry_run))
    if not dry_run:
        st.save(state)
    return results
