"""Retry with exponential backoff + full jitter, for transient failures only."""

from __future__ import annotations

import random
import time
from collections.abc import Callable
from typing import TypeVar

T = TypeVar("T")


class TransientError(Exception):
    """Network blips, timeouts, 5xx: safe to retry."""


class LoginExpired(Exception):
    """The saved session is gone. Never retried: a human must sign in again."""


class NeedsHuman(Exception):
    """A step only a human may do (phone, card, ID, captcha, OAuth approval)."""

    def __init__(self, kind: str, prompt: str):
        super().__init__(prompt)
        self.kind = kind
        self.prompt = prompt


class SetupError(Exception):
    """Something is missing locally (e.g. Playwright). Never retried: retrying cannot fix it."""


class Forbidden(Exception):
    """The site's terms forbid automating this action."""


RETRYABLE: tuple[type[BaseException], ...] = (TransientError, TimeoutError, ConnectionError)


def backoff_delays(attempts: int, base: float, cap: float, rng: random.Random | None = None) -> list[float]:
    rng = rng or random.Random()
    return [rng.uniform(0, min(cap, base * (2**i))) for i in range(max(0, attempts - 1))]


def retry(
    fn: Callable[[], T],
    attempts: int = 3,
    base: float = 2.0,
    cap: float = 30.0,
    retry_on: tuple[type[BaseException], ...] = RETRYABLE,
    sleep: Callable[[float], None] = time.sleep,
    on_retry: Callable[[int, BaseException], None] | None = None,
    rng: random.Random | None = None,
) -> T:
    delays = backoff_delays(attempts, base, cap, rng)
    for i in range(attempts):
        try:
            return fn()
        except retry_on as e:
            if i == attempts - 1:
                raise
            if on_retry:
                on_retry(i + 1, e)
            sleep(delays[i])
    raise AssertionError("unreachable")
