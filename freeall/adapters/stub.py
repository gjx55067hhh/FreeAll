"""Generic SOP-only adapter used by every catalog offer without a dedicated module."""

from __future__ import annotations

from .base import Adapter, Context, Result


class Stub(Adapter):
    kind = "stub"
    selectors_verified = True

    def __init__(self, offer_id: str = "stub"):
        self.id = offer_id

    def claim(self, ctx: Context) -> Result:
        url = ctx.offer.data.get("claim_url") or ctx.offer.url
        return Result("reminder", f"Follow sop/{ctx.offer.id}.md and claim at {url}")

    def checkin(self, ctx: Context) -> Result:
        if ctx.offer.category == "daily-checkin":
            return Result("reminder", f"Check in by hand at {ctx.offer.url} (no adapter yet; PRs welcome)")
        return Result("not_supported", "Refreshes on its own; nothing to check in.")
