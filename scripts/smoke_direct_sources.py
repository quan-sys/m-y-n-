"""Live smoke test for the public Vietcap/KBS data used by the screener (calls the real websites).

    python scripts/smoke_direct_sources.py

For a few tickers it fetches fresh statements, prices and share counts, then compares them with the
saved real responses of the 2026-10-29 run (archive/runs/2026-10-29/raw). It prints PASS/FAIL per check
and exits non-zero on any failure. It writes nothing except smoke_output/direct_sources/.
"""
from __future__ import annotations

import sys
import time
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import pandas as pd  # noqa: E402

from src.screen.direct_client import DirectClient  # noqa: E402
from src.screen.freshness import expected_latest_fiscal_year  # noqa: E402
from src.screen.source_checks import check_interest_sample, check_listing  # noqa: E402
from src.theo_doi.so import today_vn  # noqa: E402

SAVED = ROOT / "archive" / "runs" / "2026-10-29" / "raw"
OUT = ROOT / "smoke_output" / "direct_sources"
TICKERS = ["VNM", "PVT", "PNJ", "VTO"]
CHECK_ITEMS = {
    "income_statement": ["net_accounting_profit_loss_before_tax", "interest_expenses", "attributable_to_parent_company"],
    "balance_sheet": ["short_term_borrowings", "long_term_borrowings", "cash_and_cash_equivalents", "paid_in_capital"],
}
failures: list[str] = []


def check(name: str, ok: bool, detail: str = "") -> None:
    print(("PASS " if ok else "FAIL ") + name + (f" — {detail}" if detail else ""), flush=True)
    if not ok:
        failures.append(name)


def main() -> int:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    OUT.mkdir(parents=True, exist_ok=True)
    client = DirectClient()
    pause = lambda: time.sleep(6)  # noqa: E731

    failures.clear()
    end = today_vn()
    start = (date.fromisoformat(end) - timedelta(days=60)).isoformat()
    try:
        listing = client.listing()
        listing.to_csv(OUT / "listing.csv", index=False)
        counts = check_listing(listing, end)
        check("KBS stock listing and dated exchange checks", True, str(counts))
    except Exception as error:
        check("KBS listing", False, f"{type(error).__name__}: {error}")
    pause()
    try:
        index = client.closes("VNINDEX", start, end, index=True)
        check("KBS VNINDEX", len(index) > 20 and index.close.iloc[-1] > 0, f"{len(index)} sessions")
    except Exception as error:
        check("KBS VNINDEX", False, f"{type(error).__name__}: {error}")
    pause()
    try:
        industries = client.industries()
        industries.to_csv(OUT / "industries.csv", index=False)
    except Exception as error:
        check("VCI industries", False, f"{type(error).__name__}: {error}")
        return 1
    pause()
    level2 = industries[industries.icb_level.eq(2)]
    check("VCI industries has ICB level 2", level2.symbol.nunique() > 1000, f"{level2.symbol.nunique()} symbols")

    for ticker in TICKERS:
        folder = OUT / ticker
        folder.mkdir(exist_ok=True)
        try:
            income = client.statement(ticker, "income_statement", "year")
            income.to_csv(folder / "income_statement_year.csv", index=False)
            year = str(expected_latest_fiscal_year(end))
            check_interest_sample(income, ticker, year)
            check(f"{ticker} annual interest_expenses", True, year)
        except Exception as error:
            check(f"{ticker} annual interest_expenses", False, f"{type(error).__name__}: {error}")
        pause()
        for op, items in CHECK_ITEMS.items():
            try:
                fresh = client.statement(ticker, op, "quarter"); pause()
            except Exception as error:
                check(f"{ticker} {op} quarter fetch", False, f"{type(error).__name__}: {error}")
                continue
            fresh.to_csv(folder / f"{op}_quarter.csv", index=False)
            periods = [c for c in fresh.columns if c[:2] == "20"]
            check(f"{ticker} {op} quarter fetch", bool(periods), f"{len(periods)} quarters, newest {periods[:1]}")
            saved_path = SAVED / ticker / f"{op}.csv"
            if not saved_path.exists():
                continue
            saved = pd.read_csv(saved_path)
            shared = [c for c in saved.columns if c in fresh.columns and c[:2] == "20"]
            for item in items:
                a = saved.loc[saved.item_id.eq(item), shared]
                b = fresh.loc[fresh.item_id.eq(item), shared]
                if a.empty:
                    continue
                if b.empty:
                    check(f"{ticker} {op} {item} present", False, "item_id missing in fresh data")
                    continue
                av = pd.to_numeric(a.iloc[0], errors="coerce")
                bv = pd.to_numeric(b.iloc[0], errors="coerce")
                same = ((av - bv).abs() <= 1) | (av.isna() & bv.isna())
                check(f"{ticker} {op} {item} matches saved 29/10 values", bool(same.all()), f"periods {shared}; diffs {(av - bv).to_dict() if not same.all() else 0}")
        try:
            annual = client.statement(ticker, "cash_flow", "year"); pause()
            annual.to_csv(folder / "cash_flow_year.csv", index=False)
            years = [c for c in annual.columns if c[:2] == "20"]
            has_cfo = annual.item_id.eq("net_cash_inflows_outflows_from_operating_activities").any()
            check(f"{ticker} annual cash flow with CFO", bool(years) and has_cfo, f"years {years[:3]}…{years[-1:]}")
        except Exception as error:
            check(f"{ticker} annual cash flow", False, f"{type(error).__name__}: {error}")
        try:
            prices = client.price_history(ticker, start, end); pause()
            prices.to_csv(folder / "ohlcv.csv", index=False)
            close = prices.close.iloc[-1]
            check(f"{ticker} price history (thousand VND)", 1 <= close <= 2000 and len(prices) > 20, f"{len(prices)} sessions, last close {close} on {prices.time.iloc[-1]}")
        except Exception as error:
            check(f"{ticker} price history", False, f"{type(error).__name__}: {error}")
        try:
            shares = client.profile_shares(ticker); pause()
            value = pd.to_numeric(shares.outstanding_shares, errors="coerce").iloc[0]
            check(f"{ticker} outstanding shares", value > 1_000_000, f"{value:,.0f} as of {shares.as_of_date.iloc[0]}")
        except Exception as error:
            check(f"{ticker} outstanding shares", False, f"{type(error).__name__}: {error}")

    print(f"\n{len(failures)} FAIL" + (": " + ", ".join(failures) if failures else ""))
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())
