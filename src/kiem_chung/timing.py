"""How early or late a pick was, and simple early signals (SPEC_KIEM_CHUNG 1D, 1E).

Functions named ``signal_*`` use only data public on the pick date. ``earnings_trough`` and ``price_trough`` look at
later data on purpose: they MEASURE the outcome and are never used to choose a name.
"""
from __future__ import annotations

import pandas as pd

FORWARD_QUARTERS = 4
MIN_IMPROVING_QUARTERS = 2
MA_SESSIONS = 50
MAX_DROP_3M = -0.05


def _ordinal(quarter: str) -> int:
    return int(quarter[:4]) * 4 + int(quarter[-1]) - 1


def _by_ordinal(earnings: pd.DataFrame) -> dict[int, float]:
    return {_ordinal(q): float(v) for q, v in zip(earnings.quarter, earnings.value)}


def earnings_trough(earnings: pd.DataFrame, day: str) -> int | None:
    """Quarters from the latest quarter published on ``day`` to the lowest trailing-4-quarter profit within the
    next FORWARD_QUARTERS quarters. 0 = profit never went lower after the pick. None = later quarters missing."""
    published = earnings[earnings.available_from.le(day)]
    if published.empty:
        return None
    values, start = _by_ordinal(earnings), _ordinal(published.quarter.iloc[-1])
    ttm = []
    for q in range(start, start + FORWARD_QUARTERS + 1):
        window = [values.get(q - k) for k in range(4)]
        if any(v is None for v in window):
            return None
        ttm.append(sum(window))
    return ttm.index(min(ttm))


def trough_group(quarters: float | None) -> str:
    if quarters is None or pd.isna(quarters):
        return "MISSING_DATA"
    return "sau đáy" if quarters == 0 else "trước đáy 1-2 quý" if quarters <= 2 else "trước đáy từ 3 quý"


def price_trough(prices: pd.DataFrame, day: str) -> dict[str, float | None]:
    """Months since the lowest adjusted close of the previous 12 months, and the further fall in the next 12."""
    s = pd.Series(prices["close"].values, index=prices["time"].values)
    year = pd.DateOffset(years=1)
    start, end = (pd.Timestamp(day) - year).strftime("%Y-%m-%d"), (pd.Timestamp(day) + year).strftime("%Y-%m-%d")
    past, future = s[(s.index > start) & (s.index <= day)], s[(s.index > day) & (s.index <= end)]
    out: dict[str, float | None] = {"thang_tu_day_gia": None, "giam_them_12t": None}
    if len(past):
        out["thang_tu_day_gia"] = round((pd.Timestamp(day) - pd.Timestamp(past.idxmin())).days / 30.4, 1)
    if len(future) and s.index[-1] >= end:
        out["giam_them_12t"] = min(float(future.min() / future.iloc[0] - 1), 0.0)
    return out


def signal_turning(earnings: pd.DataFrame, day: str) -> bool | None:
    """Signal A, profit half only: quarterly parent profit above the same quarter a year earlier for the latest
    MIN_IMPROVING_QUARTERS published quarters. The saved data has no quarterly gross margin."""
    published = earnings[earnings.available_from.le(day)]
    if published.empty:
        return None
    values, last = _by_ordinal(published), _ordinal(published.quarter.iloc[-1])
    pairs = [(values.get(last - k), values.get(last - k - 4)) for k in range(MIN_IMPROVING_QUARTERS)]
    if any(a is None or b is None for a, b in pairs):
        return None
    return all(a > b for a, b in pairs)


def signal_price_stopped_falling(prices: pd.DataFrame, day: str) -> bool | None:
    """Signal B: close at or above its 50-session average and not down more than 5% over 3 months."""
    s = pd.Series(prices["close"].values, index=prices["time"].values)
    s = s[s.index <= day]
    earlier = s[s.index <= (pd.Timestamp(day) - pd.DateOffset(months=3)).strftime("%Y-%m-%d")]
    if len(s) < MA_SESSIONS or earlier.empty:
        return None
    return bool(s.iloc[-1] >= s.iloc[-MA_SESSIONS:].mean() and s.iloc[-1] / earlier.iloc[-1] - 1 >= MAX_DROP_3M)
