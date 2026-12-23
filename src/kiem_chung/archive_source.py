"""Point-in-time view of the REAL data already saved in this repository (docs/SPEC_KIEM_CHUNG_QUA_KHU.md, 1B, 7).

``RepoArchive`` loads the saved tables once. ``RepoArchive.at(day)`` returns a source with the same methods as
``LiveSource``, so ``src.screen.pipeline.run`` can be called unchanged for a past date. The source only hands
over sessions dated <= day and statements whose ``available_from`` <= day.

No network. Coverage: the 243 non-financial tickers with saved statements, prices up to 2026-07-22.
"""
from __future__ import annotations

from pathlib import Path

import pandas as pd

from src.data.finance_client import normalize_financial_statement

ROOT = Path(__file__).resolve().parents[2]
PAR_VALUE_VND = 10_000
SHARE_EVENTS = ("BONUS_OR_STOCK_DIV_COMPLETE", "RIGHTS_NO_SUBSCRIPTION_PRICE")
PBT, OPERATING, OTHER = "net_accounting_profit_loss_before_tax", "operating_profit_loss", "net_other_income_expenses"
FILES = {
    "raw": "data/price_history/2026-07-24/deadjusted_close.csv.gz",
    "adjusted": "data/price_history/2026-07-22/daily_close.csv.gz",
    "index": "data/price_history/2026-07-28/benchmark_daily_close.csv.gz",
    "quarterly": "data/fundamentals/quarterly_pit/2026-07-26/quarterly_items_point_in_time.csv.gz",
    "annual": "data/fundamentals/annual_pit/2026-07-26/annual_items_point_in_time.csv.gz",
    "events": "data/corporate_actions/2026-07-24/events_raw.csv",
    "listing": "archive/runs/2026-10-29/listing.csv",
    "industries": "archive/runs/2026-10-29/industries.csv",
}


def add_other_income(annual: pd.DataFrame) -> pd.DataFrame:
    """Derive net other income = profit before tax - net operating profit (VAS income statement: line 50 = 30 + 40).

    The saved annual table lacks this item and V3 needs it. The identity holds in 512/512 saved quarterly
    columns of the 2026-10-29 run (tested). Rows missing either input get no derived row.
    """
    keys = ["ticker", "fiscal_year"]
    pbt = annual[annual.item_id.eq(PBT)]
    op = annual.loc[annual.item_id.eq(OPERATING), [*keys, "value"]]
    both = pbt.merge(op, on=keys, suffixes=("", "_op"), validate="one_to_one")
    both["value"] = both["value"] - both["value_op"]
    both["item_id"] = OTHER
    return pd.concat([annual, both.drop(columns="value_op").dropna(subset=["value"])], ignore_index=True)


def to_wide(rows: pd.DataFrame, period: str) -> pd.DataFrame:
    """Long saved rows -> the raw wide statement shape (item, item_en, item_id, periods newest first)."""
    wide = rows.pivot(index="item_id", columns=period, values="value")
    wide = wide[sorted(wide.columns, reverse=True)]
    wide.columns = [str(c) for c in wide.columns]
    wide = wide.reset_index()
    wide.insert(0, "item_en", wide["item_id"])
    wide.insert(0, "item", wide["item_id"])
    return wide


def shares_on(paid_in: pd.DataFrame, events: pd.DataFrame, day: str) -> float:
    """Shares outstanding on ``day``: latest PUBLISHED year-end paid-in capital / 10,000, rolled forward by the
    stock dividends, bonus issues and rights whose ex-date lies in (that year-end, day].

    Without the roll-forward a stock that split after its last annual report would show a halved price against an
    old share count and look twice as cheap as it was. Private placements and ESOP are picked up one report later.
    """
    known = paid_in[paid_in.available_from.le(day) & paid_in.value.gt(0)].sort_values("fiscal_year")
    if known.empty:
        raise ValueError("SHARE_COUNT_MISSING")
    base = known.iloc[-1]
    later = events[events.exright_date.gt(str(base.period_end)) & events.exright_date.le(day)]
    return float(base.value) / PAR_VALUE_VND * float((1 + later.exercise_ratio).prod())


class RepoArchive:
    def __init__(self, frames: dict[str, pd.DataFrame]) -> None:
        self.listing, self.industries = frames["listing"], frames["industries"]
        self.index = frames["index"].rename(columns={"date": "time", "close_adjusted": "close"})[["time", "close"]]
        prices = frames["adjusted"].merge(
            frames["raw"][["ticker", "date", "raw_close", "adjustment_confidence"]], on=["ticker", "date"], validate="one_to_one"
        )
        self.prices = {t: g.sort_values("date").reset_index(drop=True) for t, g in prices.groupby("ticker")}
        self.quarterly = {t: g for t, g in frames["quarterly"].groupby("ticker")}
        self.annual = {t: g for t, g in add_other_income(frames["annual"]).groupby("ticker")}
        events = frames["events"]
        events = events[events.event_class.isin(SHARE_EVENTS) & events.exright_date.notna()].copy()
        events["exright_date"] = events.exright_date.astype(str).str[:10]
        self.events = {t: g for t, g in events.groupby("ticker")}
        self._no_events = events.iloc[0:0]
        self.tickers = sorted(set(self.prices) & set(self.quarterly) & set(self.annual))
        self.last_session = max(g.date.iloc[-1] for g in self.prices.values())

    @classmethod
    def load(cls, root: Path = ROOT) -> "RepoArchive":
        return cls({name: pd.read_csv(root / path, low_memory=False) for name, path in FILES.items()})

    def adjusted(self, ticker: str) -> pd.DataFrame:
        """Dividend- and split-adjusted closes (thousand VND), full history: only for MEASURING outcomes."""
        return self.prices[ticker].rename(columns={"date": "time", "close_adjusted": "close"})[["time", "close"]]

    def earnings(self, ticker: str) -> pd.DataFrame:
        """Quarterly parent earnings with ``available_from``."""
        rows = self.quarterly[ticker]
        rows = rows[rows.item_id.eq("attributable_to_parent_company")]
        return rows[["quarter", "available_from", "value"]].dropna().sort_values("quarter").reset_index(drop=True)

    def at(self, day: str) -> "PointInTimeSource":
        return PointInTimeSource(self, day)


class PointInTimeSource:
    """Same interface as LiveSource, limited to what was public on ``as_of``."""

    name = "kiem_chung"
    stopped = None

    def __init__(self, archive: RepoArchive, as_of: str) -> None:
        self.archive, self.as_of, self.log = archive, as_of, []

    def listing(self) -> pd.DataFrame:
        frame = self.archive.listing
        return frame[frame.symbol.isin(self.archive.tickers)].copy()

    def industries(self) -> pd.DataFrame:
        return self.archive.industries  # today's classification: no history exists (spec 1B)

    def price_history(self, ticker: str) -> pd.DataFrame:
        frame = self.archive.prices[ticker]
        start = (pd.Timestamp(self.as_of) - pd.Timedelta(days=380)).strftime("%Y-%m-%d")
        frame = frame[frame.date.le(self.as_of) & frame.date.ge(start)]
        return frame.rename(columns={"date": "time", "raw_close": "close"})[["time", "close", "volume"]].copy()

    def last_price_vnd(self, ticker: str, history: pd.DataFrame) -> float:
        return float(history["close"].iloc[-1]) * 1000

    def company_shares(self, ticker: str) -> tuple[float, str]:
        rows = self.archive.annual[ticker]
        events = self.archive.events.get(ticker, self.archive._no_events)
        return shares_on(rows[rows.item_id.eq("paid_in_capital")], events, self.as_of), self.as_of

    def quarterly(self, ticker: str, op: str) -> pd.DataFrame:
        rows = self.archive.quarterly[ticker]
        rows = rows[rows.statement_type.eq(op.upper()) & rows.available_from.le(self.as_of)]
        if rows.empty:
            raise ValueError("NO_PUBLISHED_QUARTER")
        return to_wide(rows, "quarter")

    def annual(self, ticker: str) -> dict[str, pd.DataFrame]:
        rows = self.archive.annual[ticker]
        rows = rows[rows.available_from.le(self.as_of)]
        return {
            statement.lower(): normalize_financial_statement(
                to_wide(part, "fiscal_year"), ticker=ticker, statement_type=statement, company_type="NON_FINANCIAL",
                source="repo_annual_pit_archive", as_of=self.as_of,
            )
            for statement, part in rows.groupby("statement_type")
        }
