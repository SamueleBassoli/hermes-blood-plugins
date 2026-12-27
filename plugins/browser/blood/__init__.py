"""Blood Browser browser backend (local, keyless). Select with browser.cloud_provider: blood."""
from __future__ import annotations

from .provider import BloodBrowserProvider


def register(ctx) -> None:
    ctx.register_browser_provider(BloodBrowserProvider())
