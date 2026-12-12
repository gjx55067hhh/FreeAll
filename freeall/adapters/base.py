"""Common adapter interface. Every channel implements claim(), checkin() and balance().

Rules every adapter follows (enforced by `run_*` below and by review):
  * Act only on the user's own account, in the user's own local browser profile.
  * Never type a phone number, card, ID document or captcha: call ctx.human.wait(...) instead.
  * If the site's terms forbid automation (offer.tos == "forbidden"), do not drive the site:
    return a reminder that points the human at the page (SOP-only).
"""

from __future__ import annotations

import datetime as dt
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import TYPE_CHECKING, Any, Literal

from ..core.retry import Forbidden, LoginExpired, NeedsHuman, SetupError

if TYPE_CHECKING:
    from ..catalog import Offer
    from ..core.credentials import CredentialStore
    from ..core.human import HumanGate

Status = Literal["ok", "already", "needs_human", "login_expired", "failed", "skipped", "not_supported", "reminder"]


@dataclass
class Result:
    status: Status
    message: str = ""
    gained: float | None = None
    balance: float | None = None
    unit: str | None = None
    streak: int | None = None
    next_eligible: str | None = None  # ISO datetime, for cooldown channels
    expires: str | None = None
    data: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {k: v for k, v in asdict(self).items() if v not in (None, {}, "")}


@dataclass
class Context:
    offer: Offer
    config: dict[str, Any]
    human: HumanGate
    credentials: CredentialStore | None = None
    profile_dir: Path | None = None
    headless: bool = True
    dry_run: bool = False
    now: dt.datetime = field(default_factory=lambda: dt.datetime.now(dt.UTC).astimezone())

    @property
    def email(self) -> str | None:
        emails = self.config.get("profile", {}).get("emails") or []
        return emails[0] if emails else None


class Adapter:
    """Base class. Subclasses override what their channel supports."""

    id: str = "base"
    kind: Literal["browser", "api", "stub"] = "stub"
    #: False until a maintainer has run the adapter against the live site and confirmed selectors.
    selectors_verified: bool = False

    def claim(self, ctx: Context) -> Result:
        return Result("not_supported", "No automated claim; follow the SOP.")

    def checkin(self, ctx: Context) -> Result:
        return Result("not_supported", "This channel has no check-in.")

    def balance(self, ctx: Context) -> Result:
        return Result("not_supported", "Balance is not readable for this channel.")

    def login(self, ctx: Context) -> Result:
        return Result("not_supported", "Sign in on the website; this channel keeps no local session.")


def guarded(action: str, adapter: Adapter, ctx: Context) -> Result:
    """Run an adapter action with the red-line guards and map exceptions to Results."""
    if ctx.offer.tos == "forbidden" and action != "balance":
        url = ctx.offer.data.get("claim_url") or ctx.offer.url
        return Result(
            "reminder", f"{ctx.offer.name} forbids automation. Do it yourself: {url} (see sop/{ctx.offer.id}.md)"
        )
    if ctx.dry_run:
        return Result("skipped", f"dry-run: would run {adapter.id}.{action}()")
    try:
        return getattr(adapter, action)(ctx)
    except LoginExpired as e:
        return Result("login_expired", str(e) or "Session expired; sign in again with `freeall login`.")
    except NeedsHuman as e:
        return Result("needs_human", e.prompt, data={"human_step": e.kind})
    except Forbidden as e:
        return Result("reminder", str(e))
    except SetupError as e:
        return Result("failed", str(e), data={"setup": True})
