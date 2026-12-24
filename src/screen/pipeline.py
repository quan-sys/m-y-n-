"""One-command research screener: listing -> liquidity -> six annual gates -> valuation -> ranking -> red flags."""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import pandas as pd

from scripts import build_sprint9_3_historical_valuation as h
from scripts import build_sprint9_4a_value_candidates as c
from scripts import build_sprint9_5a_rebalance_targets as t
from src.backtest.eligibility import compute_eligibility
from src.backtest.engine import load_engine_config
from src.screen import annual as annual_mod
from src.screen import normalized as norm
from src.screen.flags import compute_flags
from src.screen.freshness import expected_latest_quarter, period_rank
from src.screen.liquidity import median_liquidity, prepare_history, price_change_12m
from src.screen.sources import ReplaySource, SourceStopped
from src.screen.valuation import ManualInputs, value_ticker

ROOT = Path(__file__).resolve().parents[2]
ANNUAL_ARCHIVE = ROOT / "data" / "fundamentals" / "annual_pit"
QUARTERLY_ARCHIVE = ROOT / "data" / "fundamentals" / "quarterly_pit"
MANUAL_DIR = ROOT / "manual_inputs" / "screen"


@dataclass
class RunResult:
    as_of: str
    coverage: pd.DataFrame
    gates: pd.DataFrame
    valuations: pd.DataFrame
    ranks: pd.DataFrame
    shortlist: pd.DataFrame
    restatements: pd.DataFrame
    fetch_log: pd.DataFrame
    summary: dict[str, Any] = field(default_factory=dict)
    near_miss: pd.DataFrame = field(default_factory=pd.DataFrame)
    industries: pd.DataFrame = field(default_factory=pd.DataFrame)
    short_history: pd.DataFrame = field(default_factory=pd.DataFrame)


def latest_archive_file(root: Path, name: str) -> Path:
    folders = sorted(p for p in root.iterdir() if p.is_dir() and (p / name).exists())
    if not folders:
        raise FileNotFoundError(f"no {name} under {root}")
    return folders[-1] / name


def load_manual_inputs(folder: Path = MANUAL_DIR) -> ManualInputs:
    manual = ManualInputs()
    pubs = folder / "publication_dates.json"
    if pubs.exists():
        manual.publication_dates = json.loads(pubs.read_text(encoding="utf-8"))
    shares = folder / "share_overrides.json"
    if shares.exists():
        manual.share_overrides = json.loads(shares.read_text(encoding="utf-8"))
    for attr, name in (("statement_supplements", "statement_supplements.csv"), ("cumulative_supplements", "cumulative_supplements.csv")):
        path = folder / name
        if path.exists():
            setattr(manual, attr, pd.read_csv(path))
    return manual


def build_scope(listing: pd.DataFrame, industries: pd.DataFrame, as_of: str, config: dict[str, Any], source_label: str) -> pd.DataFrame:
    icb = industries[industries.icb_level.eq(2) & industries.symbol.notna() & ~industries.com_type_code.eq("QU")]
    icb = icb.drop_duplicates(["symbol", "icb_code"])
    if icb.symbol.duplicated().any():
        raise ValueError("Conflicting ICB2 classification")
    stocks = listing[listing.type.eq("stock")].copy()
    stocks = stocks.merge(icb[["symbol", "icb_name", "com_type_code"]], on="symbol", how="left", validate="one_to_one")
    stocks["ticker"] = stocks.symbol
    stocks["source"] = source_label
    stocks["as_of"] = as_of
    stocks["data_status"] = "OK"
    stocks["reject_reason"] = ""
    financial = stocks.icb_name.fillna("").str.upper().isin([x.upper() for x in config["FINANCIAL_ICB2_EXCLUDED"]])
    stocks.loc[stocks.exchange.eq("UPCOM"), "reject_reason"] = "UPCOM_EXCLUDED_V1"
    stocks.loc[stocks.reject_reason.eq("") & ~stocks.exchange.isin(config["EXCHANGES"]), "reject_reason"] = "EXCHANGE_NOT_IN_SCOPE"
    stocks.loc[stocks.reject_reason.eq("") & financial, "reject_reason"] = "FINANCIAL_SECTOR_EXCLUDED"
    stocks.loc[stocks.reject_reason.eq("") & stocks.icb_name.isna(), "reject_reason"] = "MISSING_INDUSTRY"
    stocks.loc[stocks.ticker.isin(config["EXCLUDED_BY_USER"]), "reject_reason"] = "EXCLUDED_BY_USER"
    stocks.loc[stocks.reject_reason.eq("MISSING_INDUSTRY"), "data_status"] = "MISSING_DATA"
    return stocks.reset_index(drop=True)


def _set_reason(frame: pd.DataFrame, tickers, reason: str, status: str = "OK") -> None:
    mask = frame.ticker.isin(list(tickers)) & frame.reject_reason.eq("")
    frame.loc[mask, "reject_reason"] = reason
    if status != "OK":
        frame.loc[mask, "data_status"] = status


def run(source, *, as_of: str, config: dict[str, Any], manual: ManualInputs | None = None, log=print) -> RunResult:
    legacy = bool(getattr(source, "legacy_liquidity", False))
    manual = manual if manual is not None else load_manual_inputs()
    industries = source.industries()
    stocks = build_scope(source.listing(), industries, as_of, config, f"{source.name}_KBS_listing_VCI_industries")
    icb_codes = norm.industry_codes(industries).set_index("ticker")
    rank_mode = "TTM_V2" if legacy else str(config.get("RANK_MODE", "TTM_V2"))
    scope = stocks.loc[stocks.reject_reason.eq(""), "ticker"].tolist()
    log(f"Danh sách: {len(stocks)} mã; trong phạm vi lọc (HOSE/HNX, không tài chính): {len(scope)}")

    # ---------- 1. Liquidity ----------
    histories: dict[str, pd.DataFrame] = {}
    liquidity: dict[str, dict[str, Any]] = {}
    for position, ticker in enumerate(scope, start=1):
        try:
            if legacy:
                result = _legacy_liquidity(source, ticker, as_of)
                if result["history_needed"]:
                    histories[ticker] = source.price_history(ticker)
                    lr = median_liquidity(histories[ticker], as_of, config)
                    result["median_value_20d_vnd"] = lr.median_value_vnd
                    result["active_sessions_20d"] = lr.active_sessions
            else:
                history = source.price_history(ticker)
                histories[ticker] = history
                lr = median_liquidity(history, as_of, config)
                result = {
                    "passed": lr.passed,
                    "reason": lr.reject_reason,
                    "median_value_20d_vnd": lr.median_value_vnd,
                    "adtv_20d_close_proxy_vnd": lr.mean_value_vnd,
                    "average_volume_20d": lr.average_volume,
                    "active_sessions_20d": lr.active_sessions,
                    "latest_session": lr.latest_session,
                }
        except SourceStopped:
            raise
        except Exception as error:
            result = {"passed": False, "reason": "PRICE_HISTORY_ERROR: " + f"{type(error).__name__}: {error}"}
        liquidity[ticker] = result
        if position % 50 == 0:
            log(f"  thanh khoản: {position}/{len(scope)}")
    for ticker, result in liquidity.items():
        if not result["passed"]:
            status = "API_ERROR" if result["reason"].startswith("PRICE_HISTORY_ERROR") else "OK"
            _set_reason(stocks, [ticker], result["reason"], status)
    liquid = [t_ for t_ in scope if liquidity[t_]["passed"]]
    log(f"Qua thanh khoản: {len(liquid)}")

    # ---------- 2. Annual gates ----------
    archive_annual = pd.read_csv(latest_archive_file(ANNUAL_ARCHIVE, "annual_items_point_in_time.csv.gz"), dtype={"fiscal_year": str})
    fresh_parts = []
    norm_rows: dict[str, pd.DataFrame] = {}
    for position, ticker in enumerate(liquid, start=1):
        try:
            frames = source.annual(ticker)
        except SourceStopped:
            raise
        except Exception as error:
            log(f"  {ticker}: lỗi tải BCTC năm, dùng lịch sử đã lưu ({type(error).__name__}: {error})")
            continue
        if frames:
            try:
                norm_rows[ticker] = norm.annual_item_rows(frames)
            except Exception as error:
                log(f"  {ticker}: không lấy được khoản mục cho lợi nhuận bình quân ({type(error).__name__}: {error})")
            try:
                fresh_parts.append(annual_mod.fresh_annual_rows(frames))
            except Exception as error:
                log(f"  {ticker}: BCTC năm không chuẩn hoá được, dùng lịch sử đã lưu ({type(error).__name__}: {error})")
        if position % 25 == 0:
            log(f"  BCTC năm: {position}/{len(liquid)}")
    fresh_annual = pd.concat(fresh_parts, ignore_index=True) if fresh_parts else pd.DataFrame()
    annual, annual_restatements = annual_mod.merge_annual(archive_annual, fresh_annual, as_of)
    gate_source = "annual_pit_archive" + ("_plus_live_VCI_annual" if not fresh_annual.empty else "")
    gates = annual_mod.compute_gates(annual, set(scope), as_of, gate_source)
    gate_pass = set(gates.loc[gates.annual_gates_pass.eq(True), "ticker"])
    have_history = set(gates.ticker)
    _set_reason(stocks, [x for x in liquid if x not in have_history], "MISSING_REVIEWED_ANNUAL_HISTORY", "MISSING_DATA")
    candidates = [x for x in liquid if x in have_history]
    log(f"Có lịch sử năm: {len(candidates)}; qua đủ 6 cổng: {len(gate_pass & set(candidates))}")

    # ---------- 3. Valuation ----------
    archive_quarterly = pd.read_csv(latest_archive_file(QUARTERLY_ARCHIVE, "quarterly_items_point_in_time.csv.gz"))
    archive_quarterly["report_period"] = archive_quarterly.quarter.astype(str).str.replace("-", "", regex=False)
    archive_quarterly["period_type"] = "QUARTER"
    overrides = h.load_interest_overrides()
    engine_cfg = load_engine_config(ROOT / "config" / "screener.yaml")
    expected_q = expected_latest_quarter(as_of)
    values, restatements, eligibility = [], list(annual_restatements), []
    for position, ticker in enumerate(candidates, start=1):
        row: dict[str, Any] = {
            "ticker": ticker,
            "source": f"{source.name}_vnstock_VCI_statements_KBS_profile_quote",
            "as_of": as_of,
            "evaluation_date": as_of,
            "data_status": "OK",
            "reject_reason": "",
            "expected_quarter": expected_q,
        }
        info = stocks.set_index("ticker").loc[ticker]
        row.update(exchange=info.exchange, icb2=info.icb_name, organ_name=info.get("organ_name", ""))
        row.update({k: v_ for k, v_ in liquidity[ticker].items() if k not in ("passed", "reason", "history_needed")})
        try:
            income = source.quarterly(ticker, "income_statement")
            balance = source.quarterly(ticker, "balance_sheet")
            shares, profile_as_of = source.company_shares(ticker)
            history = histories.get(ticker)
            if history is None:
                history = source.price_history(ticker)
            price = source.last_price_vnd(ticker, history)
            outcome = value_ticker(
                ticker=ticker,
                income_raw=income,
                balance_raw=balance,
                statement_source=f"vnstock_VCI_{source.name}_{as_of}",
                price_vnd=price,
                provider_shares=shares,
                as_of=as_of,
                archive_quarterly=archive_quarterly,
                interest_overrides=overrides,
                manual=manual,
            )
            row.update(outcome.row)
            row["provider_profile_as_of"] = profile_as_of
            restatements.extend(outcome.restatements)
            hist = prepare_history(history, as_of)
            hist = hist.loc[hist.date.lt(as_of), ["date", "volume"]].assign(ticker=ticker)
            elig = compute_eligibility(
                hist,
                as_of,
                min_traded_sessions_12m=engine_cfg.min_traded_sessions_12m,
                ticker_identity_gap_days=engine_cfg.ticker_identity_gap_days,
                universe_tickers=[ticker],
            ).iloc[0]
            row["eligibility_pass"] = bool(elig.eligible)
            row["eligibility_reason"] = str(elig.reason)
            eligibility.append({"ticker": ticker, "eligible": bool(elig.eligible), "reason": str(elig.reason)})
            row["price_change_12m"] = price_change_12m(history, as_of)
            row["liquidity_pass"] = True
            newer = [
                e for e in manual.publication_dates.get(ticker, [])
                if e["published_date"] <= as_of and period_rank(e["report_period"]) > period_rank(row["quarter"])
            ]
            row["fundamental_freshness"] = "LATEST_PUBLISHED_QUARTER_USED" if not newer else "NEWER_QUARTER_PUBLISHED_PROVIDER_LAG"
            if newer:
                row.update(data_status="STALE_DATA", reject_reason=f"{newer[0]['report_period']}_PUBLISHED_BUT_REQUIRED_CURRENT_STATEMENT_ITEMS_UNAVAILABLE")
        except SourceStopped:
            raise
        except Exception as error:
            row.update(data_status="MISSING_DATA", reject_reason=f"{type(error).__name__}: {error}")
        if row.get("tev_status") not in (None, "OK"):
            row["data_status"] = "MISSING_DATA"
            row["reject_reason"] = "TEV_COMPONENTS_MISSING:" + str(row["tev_status"])
        elif row.get("tev") is not None and row["tev"] <= 0:
            row["valuation_status"] = "NON_POSITIVE_TEV"
        row.update(annual_mod.latest_annual_cash_check(annual, ticker, as_of))
        values.append(row)
        if position % 25 == 0:
            log(f"  định giá: {position}/{len(candidates)}")
    valuations = pd.DataFrame(values)
    if not valuations.empty:
        valuations = _add_normalized(valuations, norm_rows, icb_codes, as_of, config)
        valuations = _industry_relative(valuations, config)
    for row in valuations.itertuples(index=False):
        if row.data_status != "OK":
            _set_reason(stocks, [row.ticker], row.reject_reason, row.data_status)

    # ---------- 4. Ranking ----------
    near_miss = pd.DataFrame()
    if rank_mode == "NORMALIZED_V3":
        shortlist, near_miss, ranks = _rank_v3(valuations, gates, gate_pass, stocks, config)
    else:
        shortlist, ranks = _rank_v2(valuations, gates, gate_pass, eligibility, stocks, config, as_of)

    # ---------- 5. Red flags (warnings only) ----------
    if not valuations.empty:
        gate_lookup = gates.set_index("ticker")
        flags, unchecked = [], []
        for row in valuations.to_dict("records"):
            if row["ticker"] in gate_lookup.index:
                for key in ("m_score_status", "franchise_status", "fscore_status"):
                    row[key] = gate_lookup.loc[row["ticker"], key]
            raised, missing = compute_flags(row, config)
            flags.append("|".join(raised))
            unchecked.append("|".join(missing))
        valuations["flags"] = flags
        valuations["flags_unchecked"] = unchecked
        if not shortlist.empty:
            shortlist = shortlist.merge(valuations[["ticker", "flags", "flags_unchecked"]], on="ticker", how="left")
        if not near_miss.empty:
            near_miss = near_miss.merge(valuations[["ticker", "flags", "flags_unchecked"]], on="ticker", how="left")

    # ---------- 6. Industry table and short-history list (V3, information only) ----------
    industry_frame, short_history, industry_status = pd.DataFrame(), pd.DataFrame(), "NOT_BUILT_TTM_V2"
    if rank_mode == "NORMALIZED_V3":
        industry_status = "LIQUID_ONLY"
        if str(config.get("INDUSTRY_TABLE_SCOPE")) == "ALL_IN_SCOPE":
            industry_status = _fetch_market_annual(source, [x for x in scope if x not in norm_rows], norm_rows, log)
        market = _market_frame(norm_rows, icb_codes, as_of, config)
        chosen = set(shortlist.ticker) if not shortlist.empty else set()
        industry_frame = norm.industry_table(market, valuations, chosen, gate_pass, config)
        short_history = _short_history(valuations, market, config)

    restatement_frame = pd.DataFrame(restatements)
    result = RunResult(
        as_of=as_of,
        coverage=stocks,
        gates=gates,
        valuations=valuations,
        ranks=ranks,
        shortlist=shortlist,
        restatements=restatement_frame,
        fetch_log=pd.DataFrame(getattr(source, "log", [])),
        near_miss=near_miss,
        industries=industry_frame,
        short_history=short_history,
    )
    result.summary = {
        "as_of": as_of,
        "mode": source.name,
        "listed_stocks": int(len(stocks)),
        "in_scope": int(len(scope)),
        "liquid": int(len(liquid)),
        "with_annual_history": int(len(candidates)),
        "annual_gates_pass_liquid": int(len(gate_pass & set(candidates))),
        "valuations_ok": int(valuations.data_status.eq("OK").sum()) if not valuations.empty else 0,
        "shortlist_count": int(len(shortlist)),
        "shortlist_tickers": shortlist.ticker.tolist() if not shortlist.empty else [],
        "expected_latest_quarter": expected_q,
        "source_stopped": getattr(source, "stopped", None),
        "rank_mode": rank_mode,
        "norm_financial_income": config["NORM_FINANCIAL_INCOME"],
        "norm_cash_yield_cap": float(config["NORM_CASH_YIELD_CAP"]),
        "near_miss_tickers": near_miss.ticker.tolist() if not near_miss.empty else [],
        "industry_table_status": industry_status,
        "industry_groups": int(len(industry_frame)),
        "short_history_tickers": short_history.ticker.tolist() if not short_history.empty else [],
    }
    return result


def _legacy_liquidity(source: ReplaySource, ticker: str, as_of: str) -> dict[str, Any]:
    """Liquidity exactly as the 2026-10-29 overlay: one board session, then 20-session averages."""
    cfg = source.run_config
    board = source.board.set_index("symbol")
    if ticker not in board.index:
        return {"passed": False, "reason": "LOW_CURRENT_SESSION_LIQUIDITY", "history_needed": False}
    b = board.loc[ticker]
    if not (b.volume_accumulated >= cfg["initial_session_min_volume"] and b.total_value >= cfg["initial_session_min_actual_value_vnd"]):
        return {"passed": False, "reason": "LOW_CURRENT_SESSION_LIQUIDITY", "history_needed": False}
    if not source.has(ticker):
        return {"passed": False, "reason": "NOT_IN_SAVED_RUN", "history_needed": False}
    q = source.legacy_record(ticker)
    passed = (
        q["sessions_20d"] >= cfg["min_recent_sessions"]
        and q["average_volume_20d"] >= cfg["min_average_volume_20d"]
        and q["adtv_20d_close_proxy_vnd"] >= cfg["min_adtv20_close_proxy_vnd"]
        and q["latest_session"] == as_of
    )
    return {
        "passed": bool(passed),
        "reason": "" if passed else "LOW_20D_LIQUIDITY_OR_STALE_QUOTE",
        "history_needed": True,
        "average_volume_20d": q["average_volume_20d"],
        "adtv_20d_close_proxy_vnd": q["adtv_20d_close_proxy_vnd"],
        "latest_session": q["latest_session"],
    }


def _rank_v2(valuations, gates, gate_pass, eligibility, stocks, config, as_of):
    """V2 ranking, unchanged: 30% cheapest per TTM metric, top 20 per metric."""
    valid = valuations[valuations.data_status.eq("OK")].copy() if not valuations.empty else valuations
    ranked = []
    if not valid.empty:
        valuecfg = c.load_config()
        for metric in ("ebit_tev", "e_p"):
            r = c.rank_population(valid, metric=metric, population_id="ALL", config=valuecfg, run_date=as_of)
            ranked.append(r)
    ranks = pd.concat(ranked, ignore_index=True) if ranked else pd.DataFrame()
    picked = []
    if not ranks.empty:
        elig_frame = pd.DataFrame(eligibility)
        for metric in ("ebit_tev", "e_p"):
            cand = ranks[ranks.metric.eq(metric) & ranks.in_cheap_set.eq(True) & ranks.ticker.isin(gate_pass)].copy()
            cand["_rank_numeric"] = pd.to_numeric(cand.rank_in_population)
            sel = t.select_eligible_targets(cand, elig_frame).selected.copy()
            sel["selected_by_metric"] = metric
            picked.append(sel)
    selected = pd.concat(picked, ignore_index=True) if picked else pd.DataFrame()
    if selected.empty:
        shortlist = pd.DataFrame()
    else:
        summary = selected.groupby("ticker").agg(
            selected_by=("selected_by_metric", lambda x: "|".join(sorted(set(x)))),
            best_value_rank=("rank_in_population", "min"),
        ).reset_index()
        gate_cols = gates.drop(columns=["source", "as_of", "data_status", "evaluation_date"])
        shortlist = summary.merge(valuations, on="ticker", validate="one_to_one").merge(gate_cols, on="ticker", validate="one_to_one")
        shortlist = shortlist.sort_values(["best_value_rank", "adtv_20d_close_proxy_vnd"], ascending=[True, False]).reset_index(drop=True)
        if shortlist.ticker.isin(config["EXCLUDED_BY_USER"]).any():
            raise AssertionError("user-excluded ticker leaked into shortlist")

    # Reasons for valued names that did not make it.
    if not valuations.empty:
        chosen = set(shortlist.ticker) if not shortlist.empty else set()
        cheap = set(ranks.loc[ranks.in_cheap_set.eq(True), "ticker"]) if not ranks.empty else set()
        for row in valuations.itertuples(index=False):
            if row.data_status != "OK" or row.ticker in chosen:
                continue
            if row.ticker not in gate_pass:
                reason = "ANNUAL_GATES_NOT_PASSED"
            elif row.ticker not in cheap:
                reason = "OUTSIDE_CHEAP_30_PERCENT_OR_INVALID_VALUATION"
            elif not row.eligibility_pass:
                reason = "NOT_ELIGIBLE_" + str(row.eligibility_reason)
            else:
                reason = "BELOW_TOP_20_PER_METRIC"
            _set_reason(stocks, [row.ticker], reason)
        _set_reason(stocks, chosen, "SELECTED")
    return shortlist, ranks


def _add_normalized(valuations: pd.DataFrame, norm_rows: dict[str, pd.DataFrame], icb_codes: pd.DataFrame, as_of: str, config: dict[str, Any]) -> pd.DataFrame:
    """Add V3 columns (normalized earnings, ratios, ICB3/4, cyclical label) to every valuation row."""
    prefixes = config["CYCLICAL_ICB_CODES"]
    records = []
    for row in valuations.to_dict("records"):
        ticker = row["ticker"]
        rows = norm_rows.get(ticker)
        if rows is None:
            metrics = norm.normalized_metrics(pd.DataFrame(columns=norm.ROW_COLUMNS), as_of, config)
            metrics["norm_status"] = "THIEU_DU_LIEU_NAM"
        else:
            metrics = norm.normalized_metrics(rows, as_of, config)
        row.update(metrics)
        norm.add_normalized_ratios(row)
        codes = icb_codes.loc[ticker].to_dict() if ticker in icb_codes.index else {}
        row.update(codes)
        row["cyclical_industry"] = norm.is_cyclical([codes.get(k) for k in ("icb2_code", "icb3_code", "icb4_code")], prefixes)
        records.append(row)
    return pd.DataFrame(records)


def _rank_v3(valuations: pd.DataFrame, gates: pd.DataFrame, gate_pass: set[str], stocks: pd.DataFrame, config: dict[str, Any]):
    """V3 ranking on normalized earnings. The cyclical label is never an input here."""
    shortlist, near_miss, reasons = norm.rank_normalized(valuations, gate_pass, gates, config)
    gate_cols = gates.drop(columns=["source", "as_of", "data_status", "evaluation_date"], errors="ignore")
    if not shortlist.empty:
        shortlist = shortlist.merge(gate_cols, on="ticker", how="left", validate="one_to_one")
        shortlist["selected_by"] = "normalized_v3"
        if shortlist.ticker.isin(config["EXCLUDED_BY_USER"]).any():
            raise AssertionError("user-excluded ticker leaked into shortlist")
    if not near_miss.empty:
        near_miss = near_miss.merge(gate_cols, on="ticker", how="left", validate="one_to_one")
    for ticker, reason in reasons.items():
        _set_reason(stocks, [ticker], reason)
    if not shortlist.empty:
        _set_reason(stocks, set(shortlist.ticker), "SELECTED")
    ranks = pd.DataFrame()
    if not valuations.empty:
        keep = [c_ for c_ in ("ticker", "norm_e_p", "norm_ebit_tev", "norm_pe", "norm_status") if c_ in valuations]
        ranks = valuations[keep].copy()
    return shortlist, near_miss, ranks


def _fetch_market_annual(source, tickers: list[str], norm_rows: dict[str, pd.DataFrame], log) -> str:
    """Annual statements for in-scope names that are not liquid, for the industry table only.

    A stop request from the source ends this extra step but keeps the run (status PARTIAL_SOURCE_STOPPED).
    """
    if not tickers:
        return "ALL_IN_SCOPE"
    log(f"Bảng ngành: tải BCTC năm thêm cho {len(tickers)} mã (lần đầu lâu, các lần sau dùng bộ nhớ đệm)")
    failed = 0
    for position, ticker in enumerate(tickers, start=1):
        try:
            frames = source.annual(ticker)
            if frames:
                norm_rows[ticker] = norm.annual_item_rows(frames)
        except SourceStopped as stop:
            log(f"  nguồn yêu cầu dừng ở mã {ticker} ({stop}); bảng ngành chỉ dùng phần đã tải")
            return "PARTIAL_SOURCE_STOPPED"
        except Exception as error:
            failed += 1
            log(f"  {ticker}: lỗi tải BCTC năm cho bảng ngành ({type(error).__name__}: {error})")
        if position % 50 == 0:
            log(f"  bảng ngành: {position}/{len(tickers)}")
    return "ALL_IN_SCOPE" if not failed else f"ALL_IN_SCOPE_WITH_{failed}_ERRORS"


def _market_frame(norm_rows: dict[str, pd.DataFrame], icb_codes: pd.DataFrame, as_of: str, config: dict[str, Any]) -> pd.DataFrame:
    rows = []
    for ticker, frame in norm_rows.items():
        if ticker not in icb_codes.index:
            continue
        rows.append({**norm.market_row(ticker, frame, as_of, config), **icb_codes.loc[ticker].to_dict()})
    return pd.DataFrame(rows)


def _short_history(valuations: pd.DataFrame, market: pd.DataFrame, config: dict[str, Any]) -> pd.DataFrame:
    """Liquid names that cannot be ranked for lack of history, with a reference-only industry estimate."""
    if valuations.empty or "norm_status" not in valuations:
        return pd.DataFrame()
    short = valuations[valuations.data_status.eq("OK") & valuations.norm_status.isin(["THIEU_LICH_SU_CHUAN_HOA", "THIEU_DU_LIEU_NAM"])]
    if short.empty:
        return pd.DataFrame()
    margins = {}
    if not market.empty:
        m = market.copy()
        m["nhom_nganh"] = norm.industry_groups(m, int(config["INDUSTRY_MIN_NAMES"]))
        full = m[m.norm_status.eq("DU_LICH_SU")]
        margins = full.groupby("nhom_nganh")["norm_net_margin_avg"].median().to_dict()
        group_of = m.set_index("ticker")["nhom_nganh"].to_dict()
    else:
        group_of = {}
    out = []
    for row in short.to_dict("records"):
        group = group_of.get(row["ticker"], "")
        est = norm.industry_estimate(row, margins.get(group))
        out.append(
            {
                "ticker": row["ticker"],
                "nhom_nganh": group,
                "so_nam_du_lieu": row.get("norm_years_used"),
                "norm_status": row.get("norm_status"),
                "pe_4_quy": round(1 / row["e_p"], 1) if isinstance(row.get("e_p"), float) and row["e_p"] > 0 else None,
                "bien_rong_binh_quan_nganh": margins.get(group),
                **est,
                "source": "VCI_annual_statements_industry_median",
                "as_of": row.get("as_of"),
                "reject_reason": "KHONG_XEP_HANG_THIEU_LICH_SU",
            }
        )
    return pd.DataFrame(out)


def _industry_relative(valuations: pd.DataFrame, config: dict[str, Any]) -> pd.DataFrame:
    """How much cheaper (normalized P/E) each liquid name is than its industry-group median. Information only."""
    out = valuations.copy()
    if "icb3_name" not in out or "icb2_name" not in out:
        return out
    out["nhom_nganh"] = norm.industry_groups(out, int(config["INDUSTRY_MIN_NAMES"]))
    pe = pd.to_numeric(out.get("norm_pe"), errors="coerce")
    ok = out.data_status.eq("OK") & pe.gt(0)
    medians = pe[ok].groupby(out.loc[ok, "nhom_nganh"]).median()
    counts = pe[ok].groupby(out.loc[ok, "nhom_nganh"]).size()
    out["norm_pe_industry_median"] = out["nhom_nganh"].map(medians)
    out["industry_peer_count"] = out["nhom_nganh"].map(counts).fillna(0).astype(int)
    out["cheaper_than_industry_pct"] = [
        (1 - p / m) * 100 if pd.notna(p) and pd.notna(m) and m > 0 and n >= 2 else None
        for p, m, n in zip(pe, out["norm_pe_industry_median"], out["industry_peer_count"])
    ]
    return out
