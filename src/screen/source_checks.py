"""Compatibility checks on non-financial VCI statements and KBS stock listings."""
from __future__ import annotations

from datetime import date
from pathlib import Path

import pandas as pd

INTEREST = "interest_expenses"
INTEREST_IDS = {INTEREST, "in_which_interest_expenses"}
TRANSFER_DATE = date(2026, 12, 28)
TRANSFER_FILE = Path(__file__).resolve().parents[2] / "config" / "hnx_2026-12-24.txt"


def interest_frame(frame: pd.DataFrame, ticker: str) -> pd.DataFrame:
    """Canonicalise only income statements. Keep titles, periods and the original cache intact."""
    matches = frame.loc[frame.item_id.isin(INTEREST_IDS)]
    if matches.empty:
        return frame
    if len(matches) > 1:
        for col in frame.columns:
            if not str(col).startswith("20"):
                continue
            values = pd.to_numeric(matches[col], errors="raise")
            if values.nunique(dropna=False) != 1:
                raise ValueError(f"{ticker} {col}: CONFLICTING_INTEREST_EXPENSES")
    first = matches.index[0]
    if len(matches) == 1 and frame.at[first, "item_id"] == INTEREST:
        return frame
    out = frame.drop(index=matches.index[1:]).copy()
    out.at[first, "item_id"] = INTEREST
    return out.reset_index(drop=True)


def check_interest_sample(frame: pd.DataFrame, ticker: str, period: str) -> None:
    """Fail closed on the known positive controls, including a bad value in the expected period."""
    rows = frame.loc[frame.item_id.eq(INTEREST)]
    if len(rows) != 1 or period not in rows:
        raise ValueError(f"{ticker} {period}: MISSING_INTEREST_EXPENSES")
    value = pd.to_numeric(rows[period], errors="coerce").iloc[0]
    if pd.isna(value) or not float("-inf") < value < float("inf"):
        raise ValueError(f"{ticker} {period}: INVALID_INTEREST_EXPENSES")


def check_listing(listing: pd.DataFrame, day: str) -> dict[str, int]:
    """A missing venue after migration is expected. A missing stock still needs review."""
    stocks = listing.loc[listing.type.eq("stock")]
    counts = stocks.exchange.value_counts().to_dict()
    migrated = date.fromisoformat(day) >= TRANSFER_DATE
    for exchange in (("HOSE", "UPCOM") if migrated else ("HOSE", "HNX", "UPCOM")):
        if counts.get(exchange, 0) <= 200:
            raise ValueError(f"KBS {day}: {exchange} listing incomplete {counts}")
    if migrated:
        cohort = TRANSFER_FILE.read_text(encoding="utf-8").splitlines()
        if len(cohort) != 299 or len(set(cohort)) != 299:
            raise ValueError("Invalid HNX reference list for 2026-12-24")
        selected = stocks[stocks.symbol.isin(cohort)]
        missing = sorted(set(cohort) - set(selected.symbol))
        duplicate = sorted(set(selected.loc[selected.symbol.duplicated(), "symbol"]))
        wrong = sorted(set(selected.loc[~selected.exchange.eq("HOSE"), "symbol"]))
        if missing or duplicate or wrong:
            raise ValueError(f"KBS {day}: HNX transfer missing={missing}, duplicate={duplicate}, not_HOSE={wrong}")
    return counts
