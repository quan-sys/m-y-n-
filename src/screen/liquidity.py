"""Liquidity measured over recent sessions instead of a single day.

Price history from KBS is in THOUSAND VND, so traded value = close × volume × 1000.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date

import pandas as pd

PRICE_HISTORY_UNIT_MULTIPLIER = 1000


@dataclass(frozen=True)
class LiquidityResult:
    sessions: int
    active_sessions: int
    median_value_vnd: float | None
    mean_value_vnd: float | None
    average_volume: float | None
    latest_session: str
    passed: bool
    reject_reason: str


def prepare_history(history: pd.DataFrame, as_of: str) -> pd.DataFrame:
    """Sessions strictly on or before ``as_of``, oldest first, with traded value in VND."""
    required = {"time", "close", "volume"}
    missing = required - set(history.columns)
    if missing:
        raise ValueError(f"price history missing columns: {sorted(missing)}")
    frame = history.copy()
    frame["date"] = pd.to_datetime(frame["time"]).dt.strftime("%Y-%m-%d")
    if frame["date"].duplicated().any():
        raise ValueError("DUPLICATE_SESSION")
    frame = frame.loc[frame["date"].le(as_of)].sort_values("date").reset_index(drop=True)
    frame["close"] = pd.to_numeric(frame["close"], errors="coerce")
    frame["volume"] = pd.to_numeric(frame["volume"], errors="coerce")
    frame["value_vnd"] = frame["close"] * frame["volume"] * PRICE_HISTORY_UNIT_MULTIPLIER
    return frame


def median_liquidity(history: pd.DataFrame, as_of: str, config: dict) -> LiquidityResult:
    window = int(config["LIQ_WINDOW_SESSIONS"])
    frame = prepare_history(history, as_of)
    recent = frame.tail(window)
    if recent.empty:
        return LiquidityResult(0, 0, None, None, None, "", False, "NO_PRICE_HISTORY")
    latest = str(recent["date"].iloc[-1])
    active = int(recent["volume"].fillna(0).gt(0).sum())
    median_value = float(recent["value_vnd"].fillna(0).median())
    mean_value = float(recent["value_vnd"].fillna(0).mean())
    average_volume = float(recent["volume"].fillna(0).mean())
    stale_days = (date.fromisoformat(as_of) - date.fromisoformat(latest)).days
    reason = ""
    if len(recent) < window:
        reason = "FEWER_THAN_WINDOW_SESSIONS"
    elif stale_days > int(config["LIQ_MAX_QUOTE_STALENESS_DAYS"]):
        reason = "STALE_QUOTE"
    elif active < int(config["LIQ_MIN_ACTIVE_SESSIONS"]):
        reason = "TOO_FEW_ACTIVE_SESSIONS_20D"
    elif median_value < float(config["LIQ_MIN_MEDIAN_VALUE_VND"]):
        reason = "LOW_MEDIAN_VALUE_20D"
    return LiquidityResult(
        sessions=len(recent),
        active_sessions=active,
        median_value_vnd=median_value,
        mean_value_vnd=mean_value,
        average_volume=average_volume,
        latest_session=latest,
        passed=reason == "",
        reject_reason=reason,
    )


def price_change_12m(history: pd.DataFrame, as_of: str) -> float | None:
    """Last close divided by the first close at least ~12 months earlier, minus one."""
    frame = prepare_history(history, as_of).dropna(subset=["close"])
    if len(frame) < 2:
        return None
    cutoff = (pd.Timestamp(as_of) - pd.DateOffset(years=1)).strftime("%Y-%m-%d")
    earlier = frame.loc[frame["date"].le(cutoff)]
    if earlier.empty:
        start = frame.iloc[0]
        # Require the history to start within two weeks of the one-year mark.
        if (pd.Timestamp(start["date"]) - pd.Timestamp(cutoff)).days > 14:
            return None
    else:
        start = earlier.iloc[-1]
    if not start["close"] or start["close"] <= 0:
        return None
    return float(frame["close"].iloc[-1] / start["close"] - 1)
