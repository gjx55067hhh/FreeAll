"""Playwright helpers shared by browser adapters.

Each channel gets its own persistent profile in ~/.freeall/browser/<channel>. The human signs in once
(`freeall login <channel>`, headed window); later check-ins reuse that local session. Nothing is uploaded.
Selectors are best-effort and tried in order; every adapter built on this says whether a maintainer has
verified them against the live site (Adapter.selectors_verified).
"""

from __future__ import annotations

import contextlib
import re
from collections.abc import Iterator, Sequence
from typing import Any

from .. import paths
from ..core.retry import LoginExpired, SetupError, TransientError
from .base import Context, Result

NUM_RE = re.compile(r"(\d[\d,\.]*)\s*([kKmM]?)")


def require_playwright():
    try:
        from playwright.sync_api import sync_playwright
    except ImportError as e:  # pragma: no cover - depends on optional extra
        raise SetupError(
            "Playwright is not installed. Run: pip install 'freeall[browser]' && playwright install chromium"
        ) from e
    return sync_playwright


@contextlib.contextmanager
def page(ctx: Context, headless: bool | None = None) -> Iterator[Any]:
    sync_playwright = require_playwright()
    profile = ctx.profile_dir or (paths.home() / "browser" / ctx.offer.id)
    profile.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as p:
        browser = p.chromium.launch_persistent_context(
            str(profile),
            headless=ctx.headless if headless is None else headless,
            viewport={"width": 1280, "height": 860},
        )
        try:
            pg = browser.pages[0] if browser.pages else browser.new_page()
            pg.set_default_timeout(15_000)
            pg.set_default_navigation_timeout(30_000)
            yield pg
        except Exception as e:
            name = type(e).__name__
            if name in {"TimeoutError", "Error"} and not isinstance(e, LoginExpired):
                raise TransientError(f"browser: {e}") from e
            raise
        finally:
            browser.close()


def first_visible(pg: Any, selectors: Sequence[str], timeout_ms: int = 4000) -> Any | None:
    """Return the first locator among `selectors` that becomes visible, else None."""
    for sel in selectors:
        loc = pg.locator(sel).first
        try:
            loc.wait_for(state="visible", timeout=timeout_ms)
            return loc
        except Exception:
            continue
    return None


def any_visible(pg: Any, selectors: Sequence[str], timeout_ms: int = 2500) -> bool:
    return first_visible(pg, selectors, timeout_ms) is not None


def parse_number(text: str | None) -> float | None:
    if not text:
        return None
    m = NUM_RE.search(text.replace("\u00a0", " "))
    if not m:
        return None
    n = float(m.group(1).replace(",", ""))
    mult = {"k": 1e3, "m": 1e6}.get(m.group(2).lower(), 1)
    return n * mult


def read_number(pg: Any, selectors: Sequence[str]) -> float | None:
    loc = first_visible(pg, selectors, 3000)
    if loc is None:
        return None
    try:
        return parse_number(loc.inner_text())
    except Exception:
        return None


def ensure_logged_in(pg: Any, logged_out_markers: Sequence[str], channel: str) -> None:
    if any_visible(pg, logged_out_markers):
        raise LoginExpired(f"Not signed in to {channel}. Run `freeall login {channel}` and sign in in the window.")


def interactive_login(ctx: Context, url: str, logged_in_markers: Sequence[str]) -> Result:
    """Open a headed window; the human signs in (OAuth, captcha, 2FA are theirs). Session stays local."""
    with page(ctx, headless=False) as pg:
        pg.goto(url, wait_until="domcontentloaded")
        ctx.human.wait("login", f"{ctx.offer.name} at {url}")
        if not any_visible(pg, logged_in_markers, 8000):
            return Result("failed", "Could not confirm sign-in; check the window and run `freeall login` again.")
    return Result("ok", f"Signed in to {ctx.offer.name}; session saved locally.")


def email_signup(
    ctx: Context, url: str, email_inputs: Sequence[str], submit: Sequence[str], code_inputs: Sequence[str] = ()
) -> Result:
    """Automate only the email-only part of a sign-up. Everything else pauses for the human."""
    if not ctx.email:
        return Result("needs_human", "No email in config; run `freeall init`.", data={"human_step": "email"})
    with page(ctx, headless=False) as pg:
        pg.goto(url, wait_until="domcontentloaded")
        box = first_visible(pg, email_inputs, 8000)
        if box is None:
            ctx.human.wait("login", f"Sign up at {url} (email field not found automatically)")
            return Result("ok", "Human completed sign-up.")
        box.fill(ctx.email)
        btn = first_visible(pg, submit, 3000)
        if btn is not None:
            btn.click()
        if code_inputs:
            code_box = first_visible(pg, code_inputs, 15000)
            if code_box is not None:
                code_box.fill(ctx.human.value("email_code", f"sent to your inbox by {ctx.offer.name}"))
                pg.keyboard.press("Enter")
        ctx.human.wait("captcha", "finish any captcha / phone / OAuth step the site shows, if any")
    return Result("ok", f"Signed up to {ctx.offer.name}; run `freeall checkin {ctx.offer.id}` next.")
