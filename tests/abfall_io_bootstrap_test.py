"""Regression test: an API bootstrap 403 uses the confirmed form endpoint."""

import asyncio
from pathlib import Path
import sys
import types

ROOT = Path(__file__).resolve().parents[1]
root_pkg = types.ModuleType("custom_components")
root_pkg.__path__ = [str(ROOT / "custom_components")]
sys.modules.setdefault("custom_components", root_pkg)
pkg = types.ModuleType("custom_components.schoenmackers")
pkg.__path__ = [str(ROOT / "custom_components" / "schoenmackers")]
sys.modules["custom_components.schoenmackers"] = pkg

from custom_components.schoenmackers.abfall_io import (  # noqa: E402
    _FALLBACK_WIDGET_URL,
    _discover_widget_url,
)


class FakeResponse:
    def __init__(self, status: int, body: str):
        self.status = status
        self._body = body.encode()
        self.charset = "utf-8"

    async def __aenter__(self):
        return self

    async def __aexit__(self, *_args):
        return None

    def raise_for_status(self):
        if self.status >= 400:
            raise AssertionError(f"Unexpected HTTP {self.status}")

    async def read(self):
        return self._body


class FakeSession:
    def __init__(self):
        self.calls = []

    def get(self, url, **kwargs):
        self.calls.append((url, kwargs))
        if len(self.calls) == 1:
            return FakeResponse(
                200,
                '<html><script src="https://api.abfall.io/?key=public-key"></script></html>',
            )
        return FakeResponse(403, "Forbidden")


async def _run():
    session = FakeSession()
    endpoint = await _discover_widget_url(session)
    assert endpoint == _FALLBACK_WIDGET_URL, endpoint
    assert len(session.calls) == 2
    api_headers = session.calls[1][1]["headers"]
    assert api_headers["Referer"] == "https://www.schoenmackers.de/"
    assert "Mozilla/5.0" in api_headers["User-Agent"]


asyncio.run(_run())
print("OK: bootstrap HTTP 403 falls back to the HAR-confirmed widget URL")
