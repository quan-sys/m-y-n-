"""Estimate historical (unadjusted) prices from KBS adjusted prices (docs/SPEC_KIEM_CHUNG_QUA_KHU.md, 1B, owner choice
19/12/2026: "estimate, measure the error first").

KBS returns prices adjusted for splits, stock dividends and cash dividends, relative to the latest session R.
For a past date t:
    raw(t) ~= adj(t) x shares(R) / shares(t) / F_cash(t)
- shares(R)/shares(t) undoes splits and stock dividends (shares from paid-in capital / 10,000 VND par);
- F_cash(t) = product over later fiscal years of (1 - cash dividend yield), undoing the cash-dividend adjustment.
This is an APPROXIMATION (not exact for rights issues or private placements). Its error is measured against the
repository's reconstructed raw closes before it is used (scripts/kiem_chung_hieu_chinh.py).
"""
from __future__ import annotations

import re

import pandas as pd

PAR_VALUE_VND = 10_000
PAID_IN_ITEM = "paid_in_capital"


def quarterly_paid_in(balance_raw: pd.DataFrame) -> pd.Series:
    """Wide VCI quarterly balance sheet -> paid-in capital indexed by quarter-end date (YYYY-MM-DD)."""
    rows = balance_raw[balance_raw["item_id"].astype(str).eq(PAID_IN_ITEM)]
    if rows.empty:
        return pd.Series(dtype=float)
    row = rows.iloc[0]
    out = {}
    for col in balance_raw.columns:
        m = re.fullmatch(r"(20\d\d)-Q([1-4])", str(col))
        if not m:
            continue
        value = pd.to_numeric(row[col], errors="coerce")
        if pd.notna(value) and value > 0:
            end = pd.Period(f"{m.group(1)}Q{m.group(2)}", freq="Q").end_time.strftime("%Y-%m-%d")
            out[end] = float(value)
    return pd.Series(out).sort_index()


def annual_dividends_paid(cash_flow_normalized: pd.DataFrame) -> tuple[pd.Series, str]:
    """Cash dividends paid per fiscal year (positive VND) from a normalized annual cash-flow frame.

    Returns (series indexed by fiscal year int, item_id used). The item is found by its English name, because
    the exact item_id is not verified yet; the id used is reported so it can be checked.
    """
    frame = cash_flow_normalized
    if frame is None or frame.empty:
        return pd.Series(dtype=float), ""
    names = frame["item_en"].astype(str).str.lower()
    candidates = frame[names.str.contains("dividend") & names.str.contains("paid")]
    if candidates.empty:
        return pd.Series(dtype=float), ""
    item = str(candidates["item_id"].iloc[0])
    rows = frame[frame["item_id"].astype(str).eq(item)]
    series = pd.Series(pd.to_numeric(rows["value"], errors="coerce").abs().values, index=rows["report_period"].astype(int))
    return series.groupby(level=0).last().dropna().sort_index(), item


def shares_at(paid_in: pd.Series, day: str) -> float | None:
    known = paid_in[paid_in.index <= day]
    return float(known.iloc[-1]) / PAR_VALUE_VND if not known.empty else None


def estimate_raw_prices(adj: pd.Series, paid_in: pd.Series, dividends: pd.Series, *, cash_correction: bool = True) -> pd.Series:
    """adj: adjusted closes (thousand VND) indexed by date string, ending at the reference session R.

    Returns estimated unadjusted closes (thousand VND) for the dates where share counts are known.
    """
    adj = adj.dropna().sort_index()
    if adj.empty or paid_in.empty:
        return pd.Series(dtype=float)
    ref_day = adj.index[-1]
    shares_ref = shares_at(paid_in, ref_day)
    if not shares_ref:
        return pd.Series(dtype=float)
    share_factor = {}
    for day in adj.index:
        s = shares_at(paid_in, day)
        if s:
            share_factor[day] = shares_ref / s
    base = pd.Series({d: adj[d] * f for d, f in share_factor.items()}).sort_index()
    if not cash_correction or dividends.empty:
        return base
    # Cash-dividend factor. Yields are computed year by year going backwards from the reference year, each from
    # the (already share- and later-dividend-corrected) price level of that year. Dividends of fiscal year y are
    # assumed paid evenly through calendar year y; dividends of the reference year itself are not yet published
    # and are ignored (error at most one partial year's yield).
    ref_year = int(ref_day[:4])
    years = sorted({int(d[:4]) for d in base.index if int(d[:4]) < ref_year}, reverse=True)
    later_factor: dict[int, float] = {}
    yields: dict[int, float] = {}
    running = 1.0
    for y in years:
        later_factor[y] = running
        div = dividends.get(y)
        days = [d for d in base.index if int(d[:4]) == y]
        caps = [base[d] / running * 1000 * shares_at(paid_in, d) for d in days if shares_at(paid_in, d)]
        yields[y] = min(max(div / (sum(caps) / len(caps)), 0.0), 0.5) if div is not None and caps else 0.0
        running *= 1 - yields[y]
    out = {}
    for d, p in base.items():
        y = int(d[:4])
        if y >= ref_year:
            out[d] = p
            continue
        stamp = pd.Timestamp(d)
        frac_after = (pd.Timestamp(f"{y}-12-31") - stamp).days / 365.0
        factor = later_factor[y] * (1 - yields[y] * frac_after)
        out[d] = p / factor
    return pd.Series(out).sort_index()
