"""PixVerse Daily Login credits. NEEDS LIVE SELECTOR VERIFICATION.

30 credits are added on the first login after 00:00 UTC (expire the same day). If the task list shows a
"Claim" button for Daily Login, the adapter clicks it; otherwise the visit itself is the check-in.
"""

from ._checkin import BrowserCheckinAdapter


class PixVerse(BrowserCheckinAdapter):
    id = "pixverse"
    home_url = "https://app.pixverse.ai/"
    signup_url = "https://app.pixverse.ai/login"
    logged_in_markers = ("[class*=avatar i]", "text=/credits?/i")
    open_claim = ("[class*=credit i]",)
    claim_buttons = ("button:has-text('Claim')",)
    claimed_markers = ("text=/^Claimed$/i",)
    balance_selectors = ("[class*=credit i]", "text=/\\d[\\d,]*\\s*credits?/i")
    auto_granted = True
    unit = "credits"


ADAPTER = PixVerse()
