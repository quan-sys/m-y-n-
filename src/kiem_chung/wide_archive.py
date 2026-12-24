"""The saved 243 tickers plus the other non-financial HOSE/HNX tickers downloaded later (SPEC_KIEM_CHUNG 1B, step 2).

Two inputs differ from ``RepoArchive``:
- unadjusted prices: anchored on the exchange's published close (CafeF) near each pick date, because the closes
  reconstructed in data/price_history/2026-07-24 are wrong for some LOW-confidence tickers;
- shares of the ADDED tickers: paid-in capital at the pick quarter-end / 10,000 (no corporate-action table saved).
"""
from __future__ import annotations

from pathlib import Path

import pandas as pd

from src.kiem_chung.archive_source import FILES, PAR_VALUE_VND, ROOT, PointInTimeSource, RepoArchive

LAGS = {"quarter": 30, "year": 90}  # repo rule: days between period end and publication


def period_end(label: str) -> str:
    text = str(label).replace("-", "")
    return pd.Period(text if "Q" in text else f"{text}Q4", freq="Q").end_time.strftime("%Y-%m-%d")


def long_rows(wide: pd.DataFrame, ticker: str, statement: str, period: str, items: set[str]) -> pd.DataFrame:
    """Raw wide statement -> the saved point-in-time long shape. Empty cells are dropped, never set to zero."""
    wide = wide[wide.item_id.isin(items)].drop_duplicates("item_id")
    columns = [c for c in wide.columns if str(c).startswith("20")]
    rows = wide.melt("item_id", columns, "label", "value").assign(ticker=ticker, statement_type=statement)
    rows["value"] = pd.to_numeric(rows["value"], errors="coerce")
    rows = rows.dropna(subset=["value"])
    rows["period_end"] = rows.label.map(period_end)
    rows["available_from"] = (pd.to_datetime(rows.period_end) + pd.to_timedelta(LAGS[period], unit="D")).dt.strftime("%Y-%m-%d")
    if period == "quarter":
        rows["quarter"] = rows.label.astype(str).str.replace("-", "")
    else:
        rows["fiscal_year"] = rows.label.astype(int)
    return rows.drop(columns="label")


def read_added(folder: Path, frames: dict[str, pd.DataFrame]) -> dict[str, pd.DataFrame]:
    """Downloaded files of the added tickers in the saved tables' shape. A ticker needs all three statements."""
    out: dict[str, list[pd.DataFrame]] = {"adjusted": [], "raw": [], "quarterly": [], "annual": [], "paid_in": []}
    for path in sorted((folder / "st").glob("*_cash_flow_year.csv")):
        ticker = path.name.split("_")[0]
        prices = pd.read_csv(folder / "px" / f"{ticker}.csv")
        prices = pd.DataFrame({"ticker": ticker, "date": prices.time.astype(str).str[:10], "close_adjusted": prices.close, "volume": prices.volume})
        out["adjusted"].append(prices)
        # Placeholder only: PointInTimeSource below always rescales or withholds this column.
        out["raw"].append(prices[["ticker", "date"]].assign(raw_close=prices.close_adjusted, adjustment_confidence="ANCHORED_LATER"))
        for period, name in (("quarter", "quarterly"), ("year", "annual")):
            saved = frames[name].groupby("statement_type").item_id.agg(set)
            for statement, items in saved.items():
                wide = pd.read_csv(folder / "st" / f"{ticker}_{statement.lower()}_{period}.csv")
                out[name].append(long_rows(wide, ticker, statement, period, items))
                if period == "quarter" and statement == "BALANCE_SHEET":
                    out["paid_in"].append(long_rows(wide, ticker, statement, period, {"paid_in_capital"}))
    return {name: pd.concat(parts, ignore_index=True) for name, parts in out.items() if parts}


class WideArchive(RepoArchive):
    def __init__(self, frames: dict[str, pd.DataFrame], anchors: pd.DataFrame, paid_in: pd.DataFrame) -> None:
        super().__init__(frames)
        self.anchors = anchors.dropna(subset=["raw_close"]).set_index(["ticker", "day"])[["date", "raw_close"]].to_dict("index")
        self.paid_in = {t: g.set_index("period_end").value.sort_index() for t, g in paid_in.groupby("ticker")}

    @classmethod
    def load_wide(cls, folder: Path, pool: str = "TAT_CA", root: Path = ROOT) -> "WideArchive":
        """``pool``: CU (the 243 saved), MOI (only the added tickers) or TAT_CA."""
        frames = {name: pd.read_csv(root / path, low_memory=False) for name, path in FILES.items()}
        anchors = pd.concat([pd.read_csv(p) for p in sorted(folder.glob("raw_*.csv"))], ignore_index=True)
        added = read_added(folder, frames)
        paid_in = added.pop("paid_in")
        saved = {name: frames[name].ticker.unique() for name in added}
        for name, extra in added.items():
            extra = extra[~extra.ticker.isin(saved["quarterly"])]
            keep = frames[name][~frames[name].ticker.isin(set(extra.ticker))]
            frames[name] = {"CU": frames[name], "MOI": extra, "TAT_CA": pd.concat([keep, extra], ignore_index=True)}[pool]
        return cls(frames, anchors, paid_in)

    def at(self, day: str) -> "WideSource":
        return WideSource(self, day)


class WideSource(PointInTimeSource):
    def price_history(self, ticker: str) -> pd.DataFrame:
        """Adjusted closes scaled so that the close near ``as_of`` equals the exchange's published close.

        Without an anchor the name traded under about 1.5bn VND a day then, so the adjusted price is enough to
        show that it fails the 3bn liquidity rule; it can never be picked (``last_price_vnd`` refuses).
        """
        frame = self.archive.prices[ticker]
        start = (pd.Timestamp(self.as_of) - pd.Timedelta(days=380)).strftime("%Y-%m-%d")
        frame = frame[frame.date.le(self.as_of) & frame.date.ge(start)]
        anchor = self.archive.anchors.get((ticker, self.as_of))
        scale = 1.0
        if anchor:
            on = frame.loc[frame.date.eq(anchor["date"]), "close_adjusted"]
            scale = anchor["raw_close"] / on.iloc[0] if len(on) else float("nan")
        return pd.DataFrame({"time": frame.date, "close": frame.close_adjusted * scale, "volume": frame.volume})

    def last_price_vnd(self, ticker: str, history: pd.DataFrame) -> float:
        if (ticker, self.as_of) not in self.archive.anchors:
            raise ValueError("NO_PUBLISHED_CLOSE")
        return super().last_price_vnd(ticker, history)

    def company_shares(self, ticker: str) -> tuple[float, str]:
        paid_in = self.archive.paid_in.get(ticker)
        if paid_in is None:
            return super().company_shares(ticker)
        # The registered share count on the day is public at once; only the statement carrying it comes later.
        known = paid_in[(paid_in.index <= self.as_of) & paid_in.gt(0)]
        if known.empty:
            raise ValueError("SHARE_COUNT_MISSING")
        return float(known.iloc[-1]) / PAR_VALUE_VND, self.as_of
