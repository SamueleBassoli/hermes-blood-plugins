"""Blood Browser web_extract backend (local, keyless)."""
from __future__ import annotations

from .provider import BloodWebSearchProvider


def register(ctx) -> None:
    ctx.register_web_search_provider(BloodWebSearchProvider())
