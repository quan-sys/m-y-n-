"""Decide whether a cached financial statement must be fetched again."""
from __future__ import annotations

from datetime import date, timedelta

from src.data.finance_client import LAG_ANNUAL, LAG_QUARTER, parse_report_period


def expected_latest_quarter(as_of: str) -> str:
    """Latest quarter whose statutory publication deadline (end + LAG_QUARTER) has passed."""
    today = date.fromisoformat(as_of)
    year, quarter = today.year, (today.month - 1) // 3 + 1
    for _ in range(8):
        quarter -= 1
        if quarter == 0:
            year, quarter = year - 1, 4
        end = parse_report_period(f"{year}Q{quarter}").period_end
        if end + timedelta(days=LAG_QUARTER) <= today:
            return f"{year}Q{quarter}"
    raise AssertionError("unreachable")


def expected_latest_fiscal_year(as_of: str) -> str:
    today = date.fromisoformat(as_of)
    year = today.year - 1
    if date(year, 12, 31) + timedelta(days=LAG_ANNUAL) > today:
        year -= 1
    return str(year)


def period_rank(report_period: str) -> tuple[int, int]:
    info = parse_report_period(report_period)
    return info.period_end.year, info.period_end.month


def needs_refetch(
    *,
    cached_latest_period: str | None,
    cached_fetched_on: str | None,
    expected_period: str,
    as_of: str,
    max_age_days: int,
) -> tuple[bool, str]:
    """Return (refetch?, reason). Missing cache, an older period, or an old cache all refetch."""
    if not cached_latest_period or not cached_fetched_on:
        return True, "NO_CACHE"
    age = (date.fromisoformat(as_of) - date.fromisoformat(cached_fetched_on[:10])).days
    if age > max_age_days:
        return True, "CACHE_OLDER_THAN_MAX_AGE"
    if period_rank(cached_latest_period) < period_rank(expected_period):
        if age >= 1:
            return True, "EXPECTED_NEWER_PERIOD"
        return False, "FETCHED_TODAY_NEWER_PERIOD_NOT_YET_PUBLISHED"
    return False, "CACHE_CURRENT"
