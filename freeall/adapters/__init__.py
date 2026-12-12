"""Adapter registry: catalog `automation.adapter` -> module in this package, else the generic stub."""

from __future__ import annotations

import importlib

from .base import Adapter, Context, Result, guarded
from .stub import Stub

__all__ = ["Adapter", "Context", "Result", "guarded", "get"]

DEDICATED = {"pixai", "genspark", "pixverse", "dreamina", "altare", "openrouter"}


def get(offer) -> Adapter:
    name = offer.adapter_name
    if name in DEDICATED:
        return importlib.import_module(f"{__name__}.{name}").ADAPTER
    return Stub(offer.id)
