from datetime import datetime, timezone

from zettle_bookkeeping.api import ZettleClient


def test_purchase_retention_start_is_three_calendar_years():
    now = datetime(2026, 8, 25, 19, 0, tzinfo=timezone.utc)
    cutoff = ZettleClient._purchase_retention_start(now)
    assert cutoff == datetime(2023, 8, 25, 0, 0, tzinfo=timezone.utc)


def test_purchase_retention_start_handles_leap_day():
    now = datetime(2024, 2, 29, 12, 0, tzinfo=timezone.utc)
    cutoff = ZettleClient._purchase_retention_start(now)
    assert cutoff == datetime(2021, 2, 28, 0, 0, tzinfo=timezone.utc)
