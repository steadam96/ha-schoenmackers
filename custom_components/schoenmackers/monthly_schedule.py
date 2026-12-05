"""Monthly refresh schedule helpers."""
from __future__ import annotations
from datetime import datetime

REFRESH_HOUR = 4
REFRESH_MINUTE = 0

def next_monthly_refresh(now: datetime) -> datetime:
    """Return the next local first-of-month refresh at 04:00."""
    candidate = now.replace(day=1, hour=REFRESH_HOUR, minute=REFRESH_MINUTE, second=0, microsecond=0)
    if candidate <= now:
        if now.month == 12:
            year, month = now.year + 1, 1
        else:
            year, month = now.year, now.month + 1
        candidate = candidate.replace(year=year, month=month, day=1)
    return candidate
