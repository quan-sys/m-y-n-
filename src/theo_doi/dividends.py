"""Verified cash events only. Provider frames and the append-only ledger are never edited."""
from __future__ import annotations

from dataclasses import dataclass
from math import isfinite

import pandas as pd


@dataclass(frozen=True)
class CashEvent:
    before: str
    ex_date: str
    cash_vnd: int
    raw_before: float
    reference: float
    raw_ex: float
    notice: str

    @property
    def factor(self) -> float:
        # CafeF closes/reference in thousand VND, VSDC dividend in VND per share.
        reference = self.raw_before - self.cash_vnd / 1000
        if not 0 < reference < self.raw_before or abs(reference - self.reference) > 1e-9:
            raise ValueError(f"Invalid dividend or reference price for {self.ex_date}")
        return reference / self.raw_before


# VSDC cash amounts and CafeF GiaDongCua (previous / ex-day), GiaThamChieu (ex-day).
# Only single, verified cash events. Do not infer cash from a price drop.
EVENTS = {
    "SIP": CashEvent("2026-11-18", "2026-11-19", 4500, 49.5, 45.0, 43.75, "https://vsdc.vn/vi/ad1/202240"),
    "TV2": CashEvent("2026-12-04", "2026-12-07", 1000, 26.3, 25.3, 25.4, "https://vsdc.vn/vi/ad1/203052"),
}


class UnverifiedDividend(ValueError):
    """A known event is inside the window but the downloaded pair is inconclusive."""


def adjustment(ticker: str, prices: pd.DataFrame, start: str, end: str) -> tuple[float, str]:
    """Multiply entry only if KBS still shows BOTH original unadjusted event quotes."""
    event = EVENTS.get(ticker)
    if event is None or not start < event.ex_date <= end:
        return 1.0, ""
    days = prices.time.astype(str).str[:10]
    quotes = prices.set_index(days).close
    pair = quotes[quotes.index.isin([event.before, event.ex_date])]
    if len(pair) != 2 or not pair.index.is_unique or pair.isna().any():
        raise UnverifiedDividend(f"{ticker} {event.ex_date}: missing or duplicate event prices")
    before, after = float(pair.at[event.before]), float(pair.at[event.ex_date])
    if before == event.raw_before and after == event.raw_ex:
        return event.factor, f"CafeF|{event.notice}"
    # A later split or dividend can rescale both quotes. Allow half a KBS price unit
    # (0.001 thousand VND) on each side, but never reapply an already embedded action.
    ratio = event.reference / event.raw_ex
    if before > 0 and after > 0 and abs(before - ratio * after) <= 0.0005 * (1 + ratio):
        return 1.0, ""
    raise UnverifiedDividend(f"{ticker} {event.ex_date}: unverified KBS pair {before}, {after}")


def compare(ticker: str, prices: pd.DataFrame, start: str, end: str,
            cafef_buy: float, cafef_sell: float) -> dict:
    """Compare like-for-like holding returns, independent of the common adjustment base."""
    days = prices.time.astype(str).str[:10]
    quotes = prices.set_index(days).close
    if start >= end or not quotes.index.is_unique or start not in quotes or end not in quotes:
        raise ValueError(f"{ticker}: invalid or missing dates {start}, {end}")
    buy, sell = float(quotes.at[start]), float(quotes.at[end])
    if not all(isfinite(x) and x > 0 for x in (buy, sell, cafef_buy, cafef_sell)):
        raise ValueError(f"{ticker}: invalid close")
    factor, evidence = adjustment(ticker, prices, start, end)
    gross = sell / (buy * factor)
    # CafeF reports to 0.01 thousand VND. Allow one display unit for provider
    # rounding/truncation at either endpoint. This never authorizes a correction.
    match = abs(cafef_buy * gross - cafef_sell) <= 0.01 * (1 + gross)
    return {
        "kbs_return": sell / buy - 1,
        "cafef_return": cafef_sell / cafef_buy - 1,
        "checked_return": gross - 1 if match else None,
        "data_status": "OK" if match else "REVIEW",
        "reject_reason": "" if match else "UNEXPLAINED_ADJUSTMENT",
        "evidence": evidence,
    }
