"""Monthly refresh schedule helpers."""

from __future__ import annotations

from datetime import datetime

REFRESH_HOUR = 4
REFRESH_MINUTE = 0


def next_monthly_refresh(now: datetime) -> datetime:
    """Return the next monthly check after the current check has completed.

    The coordinator calls this immediately after a successful initial or
    scheduled check. If setup happens early on the first day of a month, that
    initial request counts as the month's check; do not make a second request
    at 04:00 a few minutes later.
    """
    candidate = now.replace(
        day=1,
        hour=REFRESH_HOUR,
        minute=REFRESH_MINUTE,
        second=0,
        microsecond=0,
    )
    if candidate <= now or (now.day == 1 and now < candidate):
        if now.month == 12:
            year, month = now.year + 1, 1
        else:
            year, month = now.year, now.month + 1
        candidate = candidate.replace(year=year, month=month, day=1)
    return candidate
