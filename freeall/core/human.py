"""The human gate. Phone, card, real-name ID, captcha and OAuth approvals are ALWAYS done by the human.

Interactive (a TTY): pause and wait for the human to finish the step in the browser window.
Non-interactive (an agent driving the CLI): raise NeedsHuman so the agent can ask its user in chat,
then re-run the command once the user says it is done.
"""

from __future__ import annotations

import sys
from collections.abc import Callable

from .retry import NeedsHuman

KINDS = {
    "phone": "Enter and verify your phone number",
    "card": "Add and verify your payment card",
    "id": "Complete real-name / identity verification",
    "captcha": "Solve the captcha",
    "oauth": "Approve the sign-in (OAuth / passkey / 2FA)",
    "email_code": "Paste the verification code from your inbox",
    "login": "Sign in to your account in the browser window",
}


class HumanGate:
    def __init__(self, interactive: bool | None = None, ask: Callable[[str], str] | None = None):
        self.interactive = sys.stdin.isatty() if interactive is None else interactive
        self._ask = ask or (lambda prompt: input(prompt))

    def wait(self, kind: str, detail: str = "") -> None:
        """Block until the human confirms they finished `kind` themselves."""
        text = f"{KINDS.get(kind, kind)}{': ' + detail if detail else ''}"
        if not self.interactive:
            raise NeedsHuman(kind, text)
        self._ask(f"\n[HUMAN STEP] {text}\n  Do it yourself in the browser window, then press Enter... ")

    def value(self, kind: str, detail: str = "") -> str:
        """Ask the human for a value FreeAll may type for them (only email codes)."""
        if kind != "email_code":
            raise ValueError("FreeAll only types email verification codes; everything else is done by the human")
        if not self.interactive:
            raise NeedsHuman(kind, f"{KINDS[kind]}{': ' + detail if detail else ''}")
        return self._ask(f"\n[HUMAN STEP] {KINDS[kind]} {detail}: ").strip()
