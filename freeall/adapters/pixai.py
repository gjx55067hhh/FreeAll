"""PixAI daily claim. NEEDS LIVE SELECTOR VERIFICATION.

Daily Check-in Bonus (10,000 credits, plus a 7-day streak ladder) resets 00:00 UTC.
It is claimed from a popup on the home page or from the Bonus/Rewards menu; the account needs a verified email.
"""

from ._checkin import BrowserCheckinAdapter


class PixAI(BrowserCheckinAdapter):
    id = "pixai"
    home_url = "https://pixai.art/"
    signup_url = "https://pixai.art/login"
    logged_in_markers = ("a[href*='/profile']", "[data-testid*=avatar i]", "img[alt*=avatar i]")
    open_claim = ("button:has-text('Bonus')", "a:has-text('Bonus')", "button:has-text('Rewards')")
    claim_buttons = ("button:has-text('Claim')", "button:has-text('Daily Claim')", "button:has-text('Check in')")
    claimed_markers = ("text=/claimed/i", "text=/come back tomorrow/i")
    balance_selectors = ("[data-testid*=credit i]", "a[href*='credit'] >> text=/\\d/", "text=/\\d[\\d,]*\\s*credits?/i")
    unit = "credits"


ADAPTER = PixAI()
