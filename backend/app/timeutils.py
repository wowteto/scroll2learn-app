from __future__ import annotations

from datetime import datetime, timezone


def iso_utc(value: datetime | None) -> str | None:
    """Serialize UTC timestamps with an explicit offset.

    SQLite returns naive datetimes even for timezone-aware columns; without the
    offset the browser would interpret them as local time (8h off in CST).
    """
    if value is None:
        return None
    if value.tzinfo is None:
        value = value.replace(tzinfo=timezone.utc)
    return value.isoformat()
