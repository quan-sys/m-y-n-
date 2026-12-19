"""Forward returns of a pick list versus VN-Index (docs/SPEC_KIEM_CHUNG_QUA_KHU.md, 1C).

Prices are KBS adjusted closes (dividends and splits), in thousand VND; a ratio of two adjusted closes is the
holding return including those events. Nothing here looks at data before the entry date except to find it.
"""
from __future__ import annotations

from dataclasses import dataclass

import pandas as pd

HORIZON_MONTHS = (3, 6, 12)


@dataclass(frozen=True)
class Window:
    entry_date: str | None
    exit_date: str | None
    status: str  # OK | NO_ENTRY_SESSION | HORIZON_NOT_REACHED | NO_EXIT_SESSION


def _sessions(series: pd.DataFrame) -> pd.Series:
    dates = pd.to_datetime(series["time"]).dt.strftime("%Y-%m-%d")
    return pd.Series(pd.to_numeric(series["close"], errors="coerce").values, index=pd.Index(dates.values)).dropna().sort_index()


def entry_exit(sessions: pd.Index, evaluation_date: str, months: int, last_available: str) -> Window:
    """Entry = first session strictly after the evaluation date; exit = last session on or before entry + months."""
    after = sessions[sessions > evaluation_date]
    if len(after) == 0:
        return Window(None, None, "NO_ENTRY_SESSION")
    entry = after[0]
    target = (pd.Timestamp(entry) + pd.DateOffset(months=months)).strftime("%Y-%m-%d")
    if target > last_available:
        return Window(entry, None, "HORIZON_NOT_REACHED")
    upto = sessions[(sessions > entry) & (sessions <= target)]
    if len(upto) == 0:
        return Window(entry, None, "NO_EXIT_SESSION")
    return Window(entry, upto[-1], "OK")


def pick_returns(prices: dict[str, pd.DataFrame], index: pd.DataFrame, picks: list[str], evaluation_date: str, last_available: str) -> pd.DataFrame:
    """One row per (ticker, horizon): return, index return on the same calendar window, excess return, status."""
    idx = _sessions(index)
    rows = []
    for months in HORIZON_MONTHS:
        w = entry_exit(idx.index, evaluation_date, months, last_available)
        for ticker in picks:
            row = {"ticker": ticker, "evaluation_date": evaluation_date, "horizon_months": months,
                   "entry_date": w.entry_date, "exit_date": w.exit_date, "status": w.status,
                   "return": None, "index_return": None, "excess_return": None}
            if w.status == "OK":
                row["index_return"] = idx[w.exit_date] / idx[w.entry_date] - 1
                series = prices.get(ticker)
                s = _sessions(series) if series is not None and not series.empty else pd.Series(dtype=float, index=pd.Index([], dtype=object))
                start = s[s.index >= w.entry_date]
                end = s[s.index <= w.exit_date]
                if start.empty or end.empty or start.index[0] != w.entry_date:
                    row["status"] = "MISSING_DATA"
                elif end.index[-1] < w.exit_date:
                    # Stopped trading before the exit: keep the last traded price, flag it (never dropped silently).
                    row["return"] = end.iloc[-1] / start.iloc[0] - 1
                    row["status"] = "STOPPED_TRADING_BEFORE_EXIT"
                else:
                    row["return"] = end.iloc[-1] / start.iloc[0] - 1
                if row["return"] is not None:
                    row["excess_return"] = row["return"] - row["index_return"]
            rows.append(row)
    return pd.DataFrame(rows)


def list_summary(per_ticker: pd.DataFrame) -> pd.DataFrame:
    """Equal-weight list return per (evaluation_date, horizon), counting how many names had data."""
    out = []
    for (date, months), g in per_ticker.groupby(["evaluation_date", "horizon_months"]):
        valid = g[g["return"].notna()]
        out.append({
            "evaluation_date": date,
            "horizon_months": months,
            "names": int(len(g)),
            "names_with_return": int(len(valid)),
            "list_return": float(valid["return"].mean()) if len(valid) else None,
            "index_return": float(g["index_return"].dropna().iloc[0]) if g["index_return"].notna().any() else None,
        })
    frame = pd.DataFrame(out)
    if not frame.empty:
        frame["excess_return"] = frame["list_return"] - frame["index_return"]
        frame["beat_index"] = frame["excess_return"] > 0
    return frame
