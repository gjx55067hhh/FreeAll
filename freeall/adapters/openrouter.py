"""OpenRouter: read the free-tier key status through the official API (httpx). No browser.

Store your key locally once:  freeall secret set openrouter api_key
"""

from __future__ import annotations

import httpx

from ..core.retry import LoginExpired, TransientError
from .base import Adapter, Context, Result

KEY_URL = "https://openrouter.ai/api/v1/key"


class OpenRouter(Adapter):
    id = "openrouter-free"
    kind = "api"
    selectors_verified = True

    def __init__(self, client: httpx.Client | None = None):
        self._client = client

    def balance(self, ctx: Context) -> Result:
        key = ctx.credentials.get(self.id, "api_key") if ctx.credentials else None
        if not key:
            return Result(
                "needs_human",
                "Create a key at https://openrouter.ai/keys, then run `freeall secret set openrouter-free api_key`",
                data={"human_step": "api_key"},
            )
        client = self._client or httpx.Client(timeout=15)
        try:
            r = client.get(KEY_URL, headers={"Authorization": f"Bearer {key}"})
        except httpx.HTTPError as e:
            raise TransientError(str(e)) from e
        if r.status_code in (401, 403):
            raise LoginExpired("OpenRouter rejected the stored key; replace it with `freeall secret set`.")
        if r.status_code >= 500:
            raise TransientError(f"OpenRouter {r.status_code}")
        r.raise_for_status()
        d = r.json().get("data", {})
        limit, usage = d.get("limit"), d.get("usage") or 0
        remaining = d.get("limit_remaining", None if limit is None else limit - usage)
        return Result(
            "ok",
            "free tier" if d.get("is_free_tier") else "paid tier",
            balance=remaining,
            unit="USD credit" if remaining is not None else None,
            data={"is_free_tier": d.get("is_free_tier"), "usage": usage, "rate_limit": d.get("rate_limit")},
        )

    def checkin(self, ctx: Context) -> Result:
        return Result("not_supported", "Quota refreshes on its own (00:00 UTC); nothing to check in.")


ADAPTER = OpenRouter()
