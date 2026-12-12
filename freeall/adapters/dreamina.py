"""Dreamina (CapCut) daily free credits. NEEDS LIVE SELECTOR VERIFICATION.

Credits become claimable 24 h after the previous claim (a rolling cooldown, not a fixed reset). When the
claim is not ready the page shows a countdown; the adapter reads it and stores `next_eligible`, so the
hourly catch-up run claims as soon as the cooldown ends.
"""

from __future__ import annotations

import datetime as dt
import re

from . import _browser as b
from ._checkin import BrowserCheckinAdapter
from .base import Context, Result

COUNTDOWN = re.compile(r"(\d{1,2}):(\d{2})(?::(\d{2}))?")


def parse_countdown(text: str | None) -> dt.timedelta | None:
    if not text:
        return None
    m = COUNTDOWN.search(text)
    if not m:
        return None
    h, mi, s = int(m.group(1)), int(m.group(2)), int(m.group(3) or 0)
    if m.group(3) is None:  # "04:42" means hours:minutes on Dreamina's credit panel
        return dt.timedelta(hours=h, minutes=mi)
    return dt.timedelta(hours=h, minutes=mi, seconds=s)


class Dreamina(BrowserCheckinAdapter):
    id = "dreamina"
    home_url = "https://dreamina.capcut.com/ai-tool/home"
    signup_url = "https://dreamina.capcut.com/ai-tool/login"
    logged_in_markers = ("[class*=avatar i]", "[class*=credit i]")
    open_claim = ("[class*=credit i]",)
    claim_buttons = ("button:has-text('Claim')", "button:has-text('Get')", "button:has-text('领取')")
    claimed_markers = ("text=/claimed/i",)
    balance_selectors = ("[class*=credit i]",)
    countdown_selectors = ("text=/\\d{1,2}:\\d{2}(:\\d{2})?/",)
    cooldown_hours = 24
    unit = "credits"

    def checkin(self, ctx: Context) -> Result:
        res = super().checkin(ctx)
        if res.status == "already":
            with b.page(ctx) as pg:
                pg.goto(self.home_url, wait_until="domcontentloaded")
                for sel in self.open_claim:
                    loc = b.first_visible(pg, [sel], 2500)
                    if loc is not None:
                        loc.click()
                loc = b.first_visible(pg, self.countdown_selectors, 3000)
                left = parse_countdown(loc.inner_text() if loc is not None else None)
            if left:
                res.next_eligible = (ctx.now + left).isoformat(timespec="minutes")
                res.message = f"cooldown: claimable at {res.next_eligible}"
        return res


ADAPTER = Dreamina()
