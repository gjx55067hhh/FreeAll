"""The sign-up queue: which offers the user has signed up for, and what happened when they tried.

States (one per offer, stored in state.json under "signups"):

    pending      not tried yet (the default for every eligible offer you don't hold)
    signed_up    the account exists; check-ins and tracking can start
    failed       the attempt failed; `reason` says why. Retried by `freeall onboard next` after a back-off
                 (1 day, then 3 days); after MAX_ATTEMPTS it waits until you reset it.
    needs_human  waiting on the user for a phone, card, ID, captcha or approval step (`steps`)
    skipped      the user chose not to take this offer

Carry-forward: a daily check-in channel is only due once its sign-up is `signed_up` (see `blocks_checkin`).
Offers you already track (state["channels"]) without a sign-up record count as signed up.
"""

from __future__ import annotations

import datetime as dt
from typing import Any

from .. import catalog as cat
from . import clock

STATES = ("pending", "signed_up", "failed", "needs_human", "skipped")
MAX_ATTEMPTS = 3
BACKOFF_DAYS = (1, 3)  # wait after the 1st and 2nd failure
HUMAN_STEPS = ("phone", "card", "id", "captcha", "oauth", "login", "email-code", "approval")


def _signups(state: dict[str, Any]) -> dict[str, dict[str, Any]]:
    return state.setdefault("signups", {})


def _holds(state: dict[str, Any], oid: str) -> bool:
    ch = state.get("channels", {}).get(oid)
    if not ch:
        return False
    keys = {"account", "last_ok", "balance", "account_status", "login_expired", "claimed"}
    return bool(keys & set(ch)) and ch.get("account_status") not in {"closed"}


def status_of(state: dict[str, Any], oid: str) -> str:
    rec = _signups(state).get(oid)
    if rec:
        return rec["status"]
    return "signed_up" if _holds(state, oid) else "pending"


def record_of(state: dict[str, Any], oid: str) -> dict[str, Any]:
    rec = dict(_signups(state).get(oid) or {})
    rec.setdefault("status", status_of(state, oid))
    return rec


def mark(
    state: dict[str, Any],
    offer: cat.Offer,
    status: str,
    reason: str | None = None,
    steps: list[str] | None = None,
    account: str | None = None,
    now: dt.datetime | None = None,
) -> dict[str, Any]:
    """Set one offer's sign-up state. Returns the stored record."""
    from . import external  # local import: external imports this module's helpers indirectly

    status = status.strip().lower().replace("-", "_")
    if status == "needs_user":
        status = "needs_human"
    if status not in STATES:
        raise ValueError(f"status must be one of {', '.join(STATES)}")
    if status == "failed" and not reason:
        raise ValueError("a failed sign-up needs --reason (what went wrong, in a sentence)")
    external.guard({"reason": reason or "", "account": account or ""})
    now = now or clock.now()
    recs = _signups(state)
    prev = recs.get(offer.id) or {}
    rec: dict[str, Any] = {"status": status, "updated": now.isoformat(timespec="seconds")}
    if reason:
        rec["reason"] = reason
    # attempts = failed tries so far; a reset to pending starts over. A failure reported again before the
    # back-off is over is the same attempt (an agent retrying early must not burn the user's 3 tries).
    early = (
        status == "failed"
        and prev.get("status") == "failed"
        and not prev.get("gave_up")
        and bool(prev.get("next_retry"))
        and clock.to_local(prev["next_retry"]) > now
    )
    attempts = 0 if status == "pending" else int(prev.get("attempts", 0)) + (status == "failed" and not early)
    rec["attempts"] = attempts
    if early:
        rec["next_retry"] = prev["next_retry"]
        rec["early"] = True
    elif status == "failed":
        if attempts >= MAX_ATTEMPTS:
            rec["gave_up"] = True
        else:
            wait = BACKOFF_DAYS[min(attempts, len(BACKOFF_DAYS)) - 1]
            rec["next_retry"] = (now + dt.timedelta(days=wait)).isoformat(timespec="minutes")
    if status == "needs_human":
        rec["steps"] = sorted(set(steps or offer.human_steps or ["approval"]))
    if account:
        rec["account"] = account
    recs[offer.id] = rec

    from . import state as st

    if status == "signed_up":
        ch = state.setdefault("channels", {}).setdefault(offer.id, {})
        ch.setdefault("account_status", "active")
        ch.setdefault("claimed", now.date().isoformat())
        if account:
            ch["account"] = account
        st.resolve_todo(state, offer.id, "signup")
    elif status == "needs_human":
        what = ", ".join(rec["steps"])
        st.add_todo(state, offer.id, "signup", reason or f"Finish signing up: {what}")
    else:
        st.resolve_todo(state, offer.id, "signup")
    return {"id": offer.id, **rec}


def retry_due(rec: dict[str, Any], now: dt.datetime | None = None) -> bool:
    if rec.get("status") != "failed" or rec.get("gave_up"):
        return False
    nxt = rec.get("next_retry")
    return not nxt or clock.to_local(nxt) <= (now or clock.now())


def blocked(state: dict[str, Any], oid: str) -> bool:
    """The account is marked blocked (`freeall track <id> --account-status blocked`): only the user unblocks it."""
    return state.get("channels", {}).get(oid, {}).get("account_status") == "blocked"


def blocks_checkin(state: dict[str, Any], oid: str) -> str | None:
    """Why a check-in channel can't run yet (None when it can)."""
    s = status_of(state, oid)
    if s == "signed_up":
        return None
    rec = _signups(state).get(oid) or {}
    if s == "failed":
        if rec.get("gave_up"):
            return f"sign-up failed: {rec.get('reason', 'unknown')} (gave up after {MAX_ATTEMPTS} tries; reset with `freeall onboard mark {oid} --status pending`)"
        return f"sign-up failed: {rec.get('reason', 'unknown')} (retried by `freeall onboard next` after the back-off)"
    if s == "needs_human":
        return f"sign-up waits on you: {', '.join(rec.get('steps') or ['a human step'])}"
    if s == "skipped":
        return "skipped at sign-up"
    return "not signed up yet (freeall onboard next)"


def queue(
    state: dict[str, Any],
    offers: list[cat.Offer],
    eligible_ids: set[str],
    now: dt.datetime | None = None,
) -> dict[str, Any]:
    """The whole onboarding picture: counts, the ordered queue, and the next offer to work on."""
    now = now or clock.now()
    rows = []
    for o in offers:
        rec = record_of(state, o.id)
        known = rec["status"] != "pending" or o.id in _signups(state)
        if not known and o.id not in eligible_ids:
            continue
        if o.is_expired(now.date()) and rec["status"] in {"pending", "failed"}:
            continue
        rows.append(
            {
                **o.summary(),
                "status": rec["status"],
                "reason": rec.get("reason"),
                "attempts": rec.get("attempts", 0),
                "next_retry": rec.get("next_retry"),
                "gave_up": bool(rec.get("gave_up")),
                "steps": rec.get("steps") or [],
                # a failed sign-up whose account you marked blocked waits for your decision: no auto-retry
                "blocked": blocked(state, o.id),
                "retry_due": retry_due(rec, now) and not blocked(state, o.id),
                "updated": rec.get("updated"),
            }
        )
    order = {"needs_human": 0, "failed": 1, "pending": 2, "signed_up": 3, "skipped": 4}

    def worth(r: dict[str, Any]) -> float:
        v = r["value_usd"]
        return float(v.get("monthly") or 0) * 12 + float(v.get("once") or 0)

    rows.sort(key=lambda r: (order[r["status"]], cat.TIER_ORDER[r["tier"]], -worth(r), r["id"]))
    counts = {s: sum(1 for r in rows if r["status"] == s) for s in STATES}
    # next: highest-value pending offer, else a failed one whose back-off has passed
    candidates = [r for r in rows if r["status"] == "pending"] + [r for r in rows if r["retry_due"]]
    candidates.sort(key=lambda r: (r["status"] != "pending", cat.TIER_ORDER[r["tier"]], -worth(r), r["id"]))
    return {
        "counts": counts,
        "total": len(rows),
        "done": counts["signed_up"],
        "next": candidates[0]["id"] if candidates else None,
        "waiting_on_you": [r["id"] for r in rows if r["status"] == "needs_human"],
        "items": rows,
    }
