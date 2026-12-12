"""Errors FreeAll reports to the user (or their agent) as a clean message instead of a traceback."""

from __future__ import annotations


class FreeAllError(Exception):
    """A problem the user can fix. `hint` says how; `code` is a stable machine-readable slug."""

    code = "error"

    def __init__(self, message: str, hint: str | None = None) -> None:
        super().__init__(message)
        self.message = message
        self.hint = hint

    def to_json(self) -> dict[str, str | None]:
        return {"status": "error", "error": self.code, "message": self.message, "hint": self.hint}


class ConfigError(FreeAllError):
    code = "bad_config"


class StateError(FreeAllError):
    code = "bad_state"


class CatalogError(FreeAllError):
    code = "bad_catalog"


class UnknownOffer(FreeAllError, KeyError):
    """Also a KeyError, so callers that catch KeyError keep working."""

    code = "unknown_offer"

    def __str__(self) -> str:  # KeyError would wrap the message in quotes
        return self.message
