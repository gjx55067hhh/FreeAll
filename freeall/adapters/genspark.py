"""Genspark Daily Gift. NEEDS LIVE SELECTOR VERIFICATION.

100 credits are granted on the first visit each day (each grant expires 24 h later). Some accounts see a
"Daily Gift" popup with a claim button instead. Grants stop once Genspark's lifetime free allowance is used.
"""

from ._checkin import BrowserCheckinAdapter


class Genspark(BrowserCheckinAdapter):
    id = "genspark"
    home_url = "https://www.genspark.ai/"
    checkin_url = "https://www.genspark.ai/"
    signup_url = "https://login.genspark.ai/"
    logged_in_markers = ("[class*=avatar i]", "button[aria-label*=account i]")
    claim_buttons = ("button:has-text('Claim')", "button:has-text('Daily Gift')", "button:has-text('领取')")
    claimed_markers = ("text=/claimed today/i",)
    balance_selectors = ("text=/\\d[\\d,]*\\s*credits?/i", "[class*=credit i]")
    auto_granted = True
    unit = "credits"


ADAPTER = Genspark()
