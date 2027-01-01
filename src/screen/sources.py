"""Where the screener gets its data.

``LiveSource`` reads the public Vietcap (statements, industries) and KBS (listing, prices, share count)
web data through ``DirectClient`` with a fixed pause between calls and a disk cache. ``ReplaySource`` reads a saved run folder (for example
archive/runs/2026-10-29) so a past run can be recomputed offline without any network call.
Both return the provider's raw tables unchanged; normalization happens later.
"""
from __future__ import annotations

import json
import re
import time
import warnings
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Any

import pandas as pd

from src.data.finance_client import normalize_financial_statement
from src.screen.direct_client import DirectClient
from src.screen.source_checks import INTEREST, check_interest_sample, check_listing, interest_frame
from src.screen.freshness import expected_latest_fiscal_year, expected_latest_quarter, needs_refetch

QUARTERLY_OPS = ("income_statement", "balance_sheet")
ANNUAL_OPS = ("income_statement", "balance_sheet", "cash_flow")
STOP_ERROR_MARKERS = ("ratelimit", "accessdenied", "challenge", "circuitopen")


class SourceStopped(RuntimeError):
    """The provider asked us to stop (rate limit / access). Remaining calls are not attempted."""


class LiveSource:
    name = "live"

    def __init__(self, *, cache_dir: Path, as_of: str, config: dict[str, Any]) -> None:
        self.cache_dir = Path(cache_dir)
        self.as_of = as_of
        self.config = config
        self.pacing = float(config["FETCH_PACING_SECONDS"])
        self.max_age = int(config["FETCH_STATEMENT_MAX_AGE_DAYS"])
        self.annual_max_age = int(config.get("FETCH_ANNUAL_MAX_AGE_DAYS", config["FETCH_STATEMENT_MAX_AGE_DAYS"]))
        self._last_call = 0.0
        self.stopped: str | None = None
        self.log: list[dict[str, Any]] = []
        self.client = DirectClient()

    # ---------- plumbing ----------
    def _call(self, label: str, func, *args, **kwargs):
        if self.stopped:
            raise SourceStopped(self.stopped)
        delay = self.pacing - (time.monotonic() - self._last_call)
        if delay > 0:
            time.sleep(delay)
        self._last_call = time.monotonic()
        try:
            with warnings.catch_warnings():
                warnings.simplefilter("ignore")
                return func(*args, **kwargs)
        except Exception as error:  # reported verbatim, never replaced by invented data
            name = type(error).__name__.lower()
            status = getattr(error, "status", None)
            if status in (401, 403, 429) or any(marker in name for marker in STOP_ERROR_MARKERS):
                self.stopped = f"{label}: {type(error).__name__}: {error}"
                raise SourceStopped(self.stopped) from error
            raise

    def _paths(self, ticker: str, op: str) -> tuple[Path, Path]:
        folder = self.cache_dir / "raw" / ticker
        return folder / f"{op}.csv", folder / f"{op}.meta.json"

    def _read_cache(self, ticker: str, op: str) -> tuple[pd.DataFrame | None, dict[str, Any]]:
        data_path, meta_path = self._paths(ticker, op)
        if not data_path.exists() or not meta_path.exists():
            return None, {}
        return pd.read_csv(data_path), json.loads(meta_path.read_text(encoding="utf-8"))

    def _write_cache(self, ticker: str, op: str, frame: pd.DataFrame, meta: dict[str, Any]) -> None:
        data_path, meta_path = self._paths(ticker, op)
        data_path.parent.mkdir(parents=True, exist_ok=True)
        frame.to_csv(data_path, index=False)
        meta_path.write_text(json.dumps(meta, ensure_ascii=False, indent=2, default=str), encoding="utf-8")

    def _record(self, ticker: str, op: str, state: str, reason: str = "") -> None:
        self.log.append({"ticker": ticker, "operation": op, "cache_state": state, "reason": reason, "as_of": self.as_of})

    def _daily(self, ticker: str, op: str, fetch) -> pd.DataFrame:
        cached, meta = self._read_cache(ticker, op)
        if cached is not None and meta.get("fetched_on") == self.as_of:
            self._record(ticker, op, "CACHED_TODAY")
            return cached
        frame = self._call(f"{ticker}:{op}", fetch)
        if not isinstance(frame, pd.DataFrame) or frame.empty:
            raise ValueError("EMPTY_REAL_RESPONSE")
        self._write_cache(ticker, op, frame, {"fetched_on": self.as_of, "observed_at": datetime.now().isoformat()})
        self._record(ticker, op, "FETCHED")
        return frame

    # ---------- market-wide ----------
    def listing(self) -> pd.DataFrame:
        def download():
            fresh = self.client.listing()
            check_listing(fresh, self.as_of)
            return fresh

        frame = self._daily("_MARKET", "listing", download)
        check_listing(frame, self.as_of)
        return frame

    def verify_annual_source(self) -> None:
        """Use fresh controls even when the entire run could be served from cache."""
        for ticker in ("PNJ", "PVT"):
            frame = self._call(f"{ticker}:check_isa8", self.client.statement, ticker, "income_statement", "year")
            check_interest_sample(frame, ticker, str(self.expected_fiscal_year()))

    def industries(self) -> pd.DataFrame:
        return self._daily("_MARKET", "industries", self.client.industries)

    # ---------- per ticker ----------
    def price_history(self, ticker: str) -> pd.DataFrame:
        start = (date.fromisoformat(self.as_of) - timedelta(days=int(self.config["FETCH_PRICE_HISTORY_DAYS"]))).isoformat()
        frame = self._daily(
            ticker, "ohlcv", lambda: self.client.price_history(ticker, start, self.as_of)
        )
        if not {"time", "close", "volume"}.issubset(frame.columns):
            raise ValueError("PRICE_SCHEMA_MISMATCH")
        return frame

    def last_price_vnd(self, ticker: str, history: pd.DataFrame) -> float:
        """KBS history prices are THOUSAND VND: multiply by 1000 exactly once."""
        ordered = history.assign(_t=pd.to_datetime(history["time"])).sort_values("_t")
        ordered = ordered.loc[ordered["_t"].dt.strftime("%Y-%m-%d").le(self.as_of)]
        return float(ordered["close"].iloc[-1]) * 1000

    def company_shares(self, ticker: str) -> tuple[float, str]:
        cached, meta = self._read_cache(ticker, "company")
        fresh_enough = cached is not None and meta.get("fetched_on") and (
            date.fromisoformat(self.as_of) - date.fromisoformat(meta["fetched_on"])
        ).days <= 7
        if fresh_enough:
            frame = cached
            self._record(ticker, "company", "CACHED")
        else:
            frame = self._call(f"{ticker}:company", lambda: self.client.profile_shares(ticker))
            if not isinstance(frame, pd.DataFrame) or frame.empty:
                raise ValueError("EMPTY_REAL_RESPONSE")
            self._write_cache(ticker, "company", frame, {"fetched_on": self.as_of})
            self._record(ticker, "company", "FETCHED")
        if "outstanding_shares" not in frame:
            raise ValueError("SHARE_COUNT_MISSING")
        match = frame[frame.symbol.astype(str).eq(ticker)] if "symbol" in frame else frame
        if len(match) != 1:
            raise ValueError("COMPANY_TICKER_MISMATCH")
        shares = pd.to_numeric(match.outstanding_shares, errors="coerce").iloc[0]
        if pd.isna(shares) or shares <= 0:
            raise ValueError("INVALID_SHARE_COUNT")
        return float(shares), str(match.iloc[0].get("as_of_date", ""))

    def quarterly(self, ticker: str, op: str) -> pd.DataFrame:
        return self._statement(ticker, op, "quarter")

    def _statement(self, ticker: str, op: str, period: str) -> pd.DataFrame:
        raw = self._raw_statement(ticker, op, period)
        if op != "income_statement":
            return raw
        frame = interest_frame(raw, ticker)
        rows = frame.loc[frame.item_id.eq(INTEREST)]
        missing = [c for c in frame.columns if str(c).startswith("20") and
                   (rows.empty or pd.isna(pd.to_numeric(rows[c], errors="coerce").iloc[0]))]
        if missing:
            self._record(ticker, op, "MISSING_DATA", f"{INTEREST}: {','.join(missing)}")
        return frame

    def _raw_statement(self, ticker: str, op: str, period: str) -> pd.DataFrame:
        key = op if period == "quarter" else f"annual_{op}"
        cached, meta = self._read_cache(ticker, key)
        expected = expected_latest_quarter(self.as_of) if period == "quarter" else expected_latest_fiscal_year(self.as_of)
        refetch, reason = needs_refetch(
            cached_latest_period=meta.get("latest_period"),
            cached_fetched_on=meta.get("fetched_on"),
            expected_period=expected,
            as_of=self.as_of,
            max_age_days=self.max_age if period == "quarter" else self.annual_max_age,
        )
        if not refetch and cached is not None:
            self._record(ticker, key, "CACHED", reason)
            return cached
        frame = self._call(f"{ticker}:{key}", lambda: self.client.statement(ticker, op, period))
        periods = [str(c) for c in frame.columns if re.fullmatch(r"20\d\d(-Q[1-4])?", str(c))]
        if not periods:
            raise ValueError("NO_PERIOD_COLUMNS")
        latest = max(periods, key=lambda x: (int(x[:4]), x)).replace("-", "")
        self._write_cache(ticker, key, frame, {"fetched_on": self.as_of, "latest_period": latest, "reason": reason})
        self._record(ticker, key, "FETCHED", reason)
        return frame

    def annual(self, ticker: str) -> dict[str, pd.DataFrame]:
        """Annual income statement, balance sheet and cash flow, normalized like the quarterly ones."""
        frames: dict[str, pd.DataFrame] = {}
        for op in ANNUAL_OPS:
            raw = self._statement(ticker, op, "year")
            frames[op] = normalize_financial_statement(
                raw,
                ticker=ticker,
                statement_type=op.upper(),
                company_type="NON_FINANCIAL",
                source="VCI_public_web_financial_statement",
                as_of=self.as_of,
            )
        return frames

    def expected_fiscal_year(self) -> str:
        return expected_latest_fiscal_year(self.as_of)


class ReplaySource:
    """Read a saved run folder laid out like archive/runs/2026-10-29."""

    name = "replay"

    def __init__(self, folder: Path, as_of: str, *, legacy_liquidity: bool = True) -> None:
        """``legacy_liquidity=True`` reproduces the saved run's one-session liquidity overlay exactly;
        False applies the new 20-session median rule to the same saved data."""
        self.legacy_liquidity = legacy_liquidity
        self.folder = Path(folder)
        self.as_of = as_of
        manifest = json.loads((self.folder / "current_input_manifest.json").read_text(encoding="utf-8"))
        self.records = {(r["ticker"], r["operation"]): r for r in manifest["records"] if r["data_status"] == "OK"}
        self.board = pd.read_csv(self.folder / "price_board_all.csv")
        self.run_config = json.loads((self.folder / "run_config.json").read_text(encoding="utf-8"))
        self.log: list[dict[str, Any]] = []
        self.stopped = None

    def listing(self) -> pd.DataFrame:
        return pd.read_csv(self.folder / "listing.csv")

    def industries(self) -> pd.DataFrame:
        return pd.read_csv(self.folder / "industries.csv")

    def _raw(self, ticker: str, op: str) -> pd.DataFrame:
        record = self.records.get((ticker, op))
        if record is None:
            raise ValueError(f"NOT_IN_SAVED_RUN:{op}")
        return pd.read_csv(self.folder / record["path"])

    def has(self, ticker: str) -> bool:
        return all((ticker, op) in self.records for op in ("income_statement", "balance_sheet", "company", "ohlcv"))

    def price_history(self, ticker: str) -> pd.DataFrame:
        frame = self._raw(ticker, "ohlcv")
        if not {"time", "close", "volume"}.issubset(frame.columns):
            raise ValueError("PRICE_SCHEMA_MISMATCH")
        return frame

    def last_price_vnd(self, ticker: str, history: pd.DataFrame) -> float:
        # The 2026-10-29 run valued with the board close price, already in VND.
        return float(self.board.set_index("symbol").loc[ticker, "close_price"])

    def company_shares(self, ticker: str) -> tuple[float, str]:
        record = self.records[(ticker, "company")]
        return float(record["outstanding_shares"]), str(record.get("provider_profile_as_of", ""))

    def quarterly(self, ticker: str, op: str) -> pd.DataFrame:
        raw = self._raw(ticker, op)
        return interest_frame(raw, ticker) if op == "income_statement" else raw

    def annual(self, ticker: str) -> dict[str, pd.DataFrame]:
        return {}

    def legacy_record(self, ticker: str) -> dict[str, Any]:
        return self.records[(ticker, "ohlcv")]
