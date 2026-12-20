"""SimpleFIN start-date / end-date: unix seconds, max 90 days."""

from __future__ import annotations

from datetime import UTC, datetime

MAX_RANGE_SECONDS = 90 * 86400


class WindowError(ValueError):
    pass


def parse_bound(value: str) -> int:
    text = (value or "").strip()
    if not text:
        raise WindowError("start and end are required")
    if text.isascii() and text.isdigit():
        return int(text)
    try:
        if len(text) == 10 and text[4] == "-" and text[7] == "-":
            dt = datetime.strptime(text, "%Y-%m-%d").replace(tzinfo=UTC)
            return int(dt.timestamp())
        dt = datetime.fromisoformat(text.replace("Z", "+00:00"))
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=UTC)
        return int(dt.timestamp())
    except ValueError as exc:
        raise WindowError("start/end must be unix seconds or ISO date") from exc


def unix_window(start: str, end: str) -> tuple[int, int]:
    s = parse_bound(start)
    e = parse_bound(end)
    if e <= s:
        raise WindowError("end must be after start")
    if e - s > MAX_RANGE_SECONDS:
        raise WindowError("window must be 90 days or less")
    return s, e
