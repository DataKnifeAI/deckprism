from datetime import UTC, datetime, timedelta

import pytest

from deckprism.window import WindowError, parse_bound, unix_window


def test_fullwidth_digits_are_not_unix():
    with pytest.raises(WindowError, match="unix seconds or ISO"):
        parse_bound("１７３６９８５６００")


def test_iso_date_to_unix_utc_midnight():
    assert parse_bound("2026-01-15") == int(datetime(2026, 1, 15, tzinfo=UTC).timestamp())


def test_unix_seconds_passthrough():
    assert parse_bound("1736985600") == 1736985600


def test_rejects_range_over_90_days():
    start = datetime(2026, 1, 1, tzinfo=UTC)
    end = start + timedelta(days=91)
    with pytest.raises(WindowError, match="90 days"):
        unix_window(str(int(start.timestamp())), str(int(end.timestamp())))


def test_accepts_90_day_range():
    start = datetime(2026, 1, 1, tzinfo=UTC)
    end = start + timedelta(days=90)
    s, e = unix_window(str(int(start.timestamp())), str(int(end.timestamp())))
    assert e - s == 90 * 86400


def test_end_must_follow_start():
    with pytest.raises(WindowError, match="after start"):
        unix_window("100", "100")
