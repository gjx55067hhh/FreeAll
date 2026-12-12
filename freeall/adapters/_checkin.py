"""A declarative base for "visit the site, click the daily claim, read the balance" channels."""

from __future__ import annotations

import datetime as dt
from collections.abc import Sequence

from . import _browser as b
from .base import Adapter, Context, Result

GENERIC_LOGGED_OUT = (
    "button:has-text('Log in')",
    "button:has-text('Sign in')",
    "a:has-text('Log in')",
    "a:has-text('Sign in')",
    "button:has-text('登录')",
    "a:has-text('登录')",
)


class BrowserCheckinAdapter(Adapter):
    kind = "browser"
    selectors_verified = False  # NEEDS LIVE SELECTOR VERIFICATION

    home_url: str = ""
    checkin_url: str = ""  # page where the claim lives (defaults to home_url)
    signup_url: str = ""
    logged_out_markers: Sequence[str] = GENERIC_LOGGED_OUT
    logged_in_markers: Sequence[str] = ()
    open_claim: Sequence[str] = ()  # clicks that reveal the claim UI (e.g. a "Daily rewards" menu)
    claim_buttons: Sequence[str] = ()
    claimed_markers: Sequence[str] = ()
    balance_selectors: Sequence[str] = ()
    streak_selectors: Sequence[str] = ()
    unit: str = "credits"
    cooldown_hours: float | None = None
    auto_granted: bool = False  # credits land on login; visiting is the check-in
    email_inputs: Sequence[str] = ("input[type=email]", "input[name=email]", "input[placeholder*='mail' i]")
    email_submit: Sequence[str] = ("button[type=submit]", "button:has-text('Continue')", "button:has-text('Sign up')")
    code_inputs: Sequence[str] = ("input[autocomplete=one-time-code]", "input[name*=code i]")

    # -- actions -------------------------------------------------------
    def login(self, ctx: Context) -> Result:
        return b.interactive_login(ctx, self.home_url, self.logged_in_markers or self.balance_selectors)

    def claim(self, ctx: Context) -> Result:
        """Sign-up: automate the email-only steps, pause for everything else, keep the session locally."""
        return b.email_signup(
            ctx, self.signup_url or self.home_url, self.email_inputs, self.email_submit, self.code_inputs
        )

    def balance(self, ctx: Context) -> Result:
        with b.page(ctx) as pg:
            pg.goto(self.checkin_url or self.home_url, wait_until="domcontentloaded")
            b.ensure_logged_in(pg, self.logged_out_markers, self.id)
            bal = b.read_number(pg, self.balance_selectors)
        return Result(
            "ok" if bal is not None else "failed",
            "" if bal is not None else "balance not found",
            balance=bal,
            unit=self.unit,
        )

    def checkin(self, ctx: Context) -> Result:
        with b.page(ctx) as pg:
            pg.goto(self.checkin_url or self.home_url, wait_until="domcontentloaded")
            pg.wait_for_timeout(2500)
            b.ensure_logged_in(pg, self.logged_out_markers, self.id)
            before = b.read_number(pg, self.balance_selectors)
            for sel in self.open_claim:
                loc = b.first_visible(pg, [sel], 2500)
                if loc is not None:
                    loc.click()
                    pg.wait_for_timeout(800)
            btn = b.first_visible(pg, self.claim_buttons, 5000) if self.claim_buttons else None
            clicked = False
            if btn is not None:
                try:
                    if btn.is_enabled():
                        btn.click()
                        clicked = True
                        pg.wait_for_timeout(2500)
                except Exception:
                    clicked = False
            already = b.any_visible(pg, self.claimed_markers, 2000) if self.claimed_markers else False
            pg.reload(wait_until="domcontentloaded")
            pg.wait_for_timeout(2000)
            after = b.read_number(pg, self.balance_selectors)
            streak = b.read_number(pg, self.streak_selectors) if self.streak_selectors else None
        gained = (after - before) if (after is not None and before is not None and after >= before) else None
        nxt = None
        if self.cooldown_hours:
            nxt = (ctx.now + dt.timedelta(hours=self.cooldown_hours)).isoformat(timespec="minutes")
        if clicked or (self.auto_granted and not already):
            return Result(
                "ok",
                "claimed" if clicked else "visited (auto-granted on login)",
                gained=gained,
                balance=after,
                unit=self.unit,
                streak=int(streak) if streak else None,
                next_eligible=nxt if clicked else None,
            )
        if already or btn is None:
            return Result(
                "already",
                "already claimed (or no claim button visible)",
                balance=after,
                unit=self.unit,
                streak=int(streak) if streak else None,
            )
        return Result("failed", "claim button found but could not be clicked", balance=after, unit=self.unit)
