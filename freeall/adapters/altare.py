"""Altare daily Bolts: SOP-ONLY.

Altare's terms forbid automating reward claims, so this adapter never drives the site. `checkin` returns a
reminder with the exact page for the human to click (the guard in base.guarded enforces this from the
catalog's automation.tos = forbidden). Balance is not scraped either.
"""

from .base import Adapter, Context, Result

DAILY_URL = "https://console.altare.gg/billing/rewards/daily"


class Altare(Adapter):
    id = "altare"
    kind = "stub"
    selectors_verified = True  # nothing to verify: no automation
    checkin_url = DAILY_URL  # where the human claims; shown by `freeall plan`

    def checkin(self, ctx: Context) -> Result:
        return Result("reminder", f"Open {DAILY_URL} and press the daily claim yourself (automation is not allowed).")

    def claim(self, ctx: Context) -> Result:
        return Result(
            "reminder", "Sign up at https://altare.gg, link Discord, then claim daily by hand. See sop/altare.md."
        )


ADAPTER = Altare()
