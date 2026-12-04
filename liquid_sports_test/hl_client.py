"""Hyperliquid public info API (documented, keyless, read-only).

Rate limit: one call every MIN_SECONDS_BETWEEN_CALLS. On an error, back off
and retry once; if that fails too, raise so the caller stops and reports.
"""
from __future__ import annotations

import time
from datetime import datetime, timezone

import requests

from .config import HL_INFO_URL, HTTP_TIMEOUT_S, MIN_SECONDS_BETWEEN_CALLS


class HLError(RuntimeError):
    pass


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class HLClient:
    def __init__(self, min_interval_s: float = MIN_SECONDS_BETWEEN_CALLS, session=None):
        self.min_interval_s = min_interval_s
        self._last = 0.0
        self.session = session or requests.Session()
        self.calls = 0

    def _wait(self):
        gap = time.monotonic() - self._last
        if gap < self.min_interval_s:
            time.sleep(self.min_interval_s - gap)

    def post_raw(self, payload: dict) -> tuple[str, datetime, datetime]:
        """Return (raw body text, requested_at, received_at). Raises HLError."""
        last_err = None
        for attempt in (1, 2):
            self._wait()
            requested = utcnow()
            try:
                self.calls += 1
                r = self.session.post(HL_INFO_URL, json=payload, timeout=HTTP_TIMEOUT_S)
                self._last = time.monotonic()
                body = r.text
                if r.status_code == 200 and body.strip() not in ("", "null"):
                    return body, requested, utcnow()
                last_err = f"HTTP {r.status_code}: {body[:120]!r}"
            except requests.RequestException as exc:
                self._last = time.monotonic()
                last_err = f"{type(exc).__name__}: {exc}"
            if attempt == 1:
                time.sleep(2 * self.min_interval_s)  # back off, retry once
        raise HLError(f"{payload} failed twice: {last_err}")

    def outcome_meta(self):
        return self.post_raw({"type": "outcomeMeta"})

    def l2book(self, coin: str):
        return self.post_raw({"type": "l2Book", "coin": coin})
