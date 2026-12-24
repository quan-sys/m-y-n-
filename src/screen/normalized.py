"""Normalized (multi-year) earnings, cycle labels, industry groups and the V3 ranking.

docs/SPEC_SCREENER_V3_CHU_KY.md; core earnings amended by docs/SPEC_LOI_NHUAN_LOI_TAI_CHINH.md.
Nothing here changes a TTM number from V2; it only adds columns, a different ranking (RANK_MODE: NORMALIZED_V3) and an industry table. The "cyclical industry" label never
changes a score: it is information for the owner only.
"""
from __future__ import annotations

import math
from typing import Any, Iterable

import pandas as pd

IS_ITEMS = (
    "attributable_to_parent_company",
    "net_profit_loss_after_tax",
    "net_accounting_profit_loss_before_tax",
    "net_other_income_expenses",
    "interest_expenses",
    "financial_income",
    "financial_expenses",
    "net_sales",
    "gross_profit",
)
BS_ITEMS = (
    "paid_in_capital",
    "owners_equity",
    "short_term_borrowings",
    "long_term_borrowings",
    "cash_and_cash_equivalents",
    "short_term_investments",
)
CF_ITEMS = ("proceeds_from_issue_of_shares",)
ITEMS_BY_STATEMENT = {"income_statement": IS_ITEMS, "balance_sheet": BS_ITEMS, "cash_flow": CF_ITEMS}
ROW_COLUMNS = ["ticker", "fiscal_year", "period_end", "available_from", "item_id", "value"]

# Same six checks, in the same order, as scripts/build_sprint9_4c_gates_as_of._all_six_pass.
GATE_CHECKS = (
    ("STA", lambda r: r.get("sta_status") == "SCORED" and not bool(r.get("high_accrual_flag"))),
    ("SNOA", lambda r: r.get("snoa_status") == "SCORED"),
    ("M_SCORE", lambda r: r.get("m_score_status") == "SCORED" and not bool(r.get("m_score_flag"))),
    ("DISTRESS", lambda r: r.get("distress_status") == "SCORED" and r.get("distress_high_risk") is False),
    ("F_SCORE", lambda r: r.get("fscore_status") == "SCORED"),
    ("FRANCHISE", lambda r: r.get("franchise_status") == "SCORED"),
)


def _num(value: Any) -> float | None:
    if value is None or isinstance(value, bool):
        return None
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    return number if math.isfinite(number) else None


def annual_item_rows(frames: dict[str, pd.DataFrame]) -> pd.DataFrame:
    """Normalized annual statement frames -> long rows of the items this module needs."""
    parts = []
    for statement, items in ITEMS_BY_STATEMENT.items():
        frame = frames.get(statement)
        if frame is None or frame.empty:
            continue
        rows = frame.loc[frame["period_type"].astype(str).eq("ANNUAL") & frame["item_id"].astype(str).isin(items)].copy()
        if rows.empty:
            continue
        rows["fiscal_year"] = rows["report_period"].astype(str)
        parts.append(rows)
    if not parts:
        return pd.DataFrame(columns=ROW_COLUMNS)
    out = pd.concat(parts, ignore_index=True)
    out["available_from"] = out["available_from"].astype(str)
    out["value"] = pd.to_numeric(out["value"], errors="coerce")
    out = out.drop_duplicates(["ticker", "fiscal_year", "item_id"], keep="last")
    return out[ROW_COLUMNS].reset_index(drop=True)


def _year_table(rows: pd.DataFrame, as_of: str) -> pd.DataFrame:
    usable = rows[rows["available_from"].astype(str).le(as_of)]
    if usable.empty:
        return pd.DataFrame()
    table = usable.pivot_table(index="fiscal_year", columns="item_id", values="value", aggfunc="last")
    table.index = table.index.astype(str)
    return table.sort_index()


def _financial_cuts(year: pd.Series, config: dict[str, Any]) -> tuple[float | None, float | None]:
    """(pre-tax cut from earnings, cut from EBIT) for net financial income; (None, None) when an input is missing.

    Earnings keep what cash and short-term investments could plausibly earn (NORM_CASH_YIELD_CAP). EBIT keeps none
    of it, because TEV already subtracts cash. A net financial LOSS is left in both: the cuts are never negative.
    """
    if config["NORM_FINANCIAL_INCOME"] == "GIU_NGUYEN":
        return 0.0, 0.0
    keys = ("financial_income", "financial_expenses", "interest_expenses", "cash_and_cash_equivalents", "short_term_investments")
    income, expenses, interest, cash, investments = (_num(year.get(key)) for key in keys)
    if None in (income, expenses, interest, cash, investments):
        return None, None
    net = income - max(abs(expenses) - abs(interest), 0.0)
    allowed = float(config["NORM_CASH_YIELD_CAP"]) * (cash + investments)
    return max(net - allowed, 0.0), max(net, 0.0)


def _core_year(year: pd.Series, config: dict[str, Any]) -> tuple[float | None, float | None, float | None]:
    """(core parent earnings, core EBIT, financial income removed before tax) of one fiscal year; None when an input is missing."""
    tax_rate = float(config["NORM_TAX_RATE"])
    cut, ebit_cut = _financial_cuts(year, config)
    get = lambda key: _num(year.get(key))  # noqa: E731
    parent, npat, pbt = get("attributable_to_parent_company"), get("net_profit_loss_after_tax"), get("net_accounting_profit_loss_before_tax")
    other, interest = get("net_other_income_expenses"), get("interest_expenses")
    earnings = None
    if parent is not None and npat is not None and other is not None and cut is not None:
        share = parent / npat if npat > 0 else 1.0
        earnings = parent - (other + cut) * (1 - tax_rate) * share
    ebit = None
    if pbt is not None and other is not None and interest is not None and ebit_cut is not None:
        ebit = pbt - other + abs(interest) - ebit_cut
    return earnings, ebit, cut


def normalized_metrics(rows: pd.DataFrame, as_of: str, config: dict[str, Any]) -> dict[str, Any]:
    """Average core earnings / core EBIT over the latest NORM_YEARS published fiscal years."""
    years_wanted = int(config["NORM_YEARS"])
    out: dict[str, Any] = {
        "norm_status": "THIEU_DU_LIEU_NAM",
        "norm_years_used": 0,
        "norm_years": "",
        "norm_earnings_avg": None,
        "norm_ebit_avg": None,
        "norm_gross_margin_avg": None,
        "norm_net_margin_avg": None,
        "norm_detail": "",
        "norm_financial_removed_avg": None,
        "norm_financial_removed_share": None,
        "latest_fy_roe": None,
        "latest_fy_debt_to_equity": None,
        "paid_in_growth_window": None,
        "share_issue_proceeds_window": None,
        "share_issue_proceeds_to_equity": None,
    }
    table = _year_table(rows, as_of)
    if table.empty:
        return out
    window = table.iloc[-years_wanted:]
    earnings, ebits, margins, net_margins, used, detail, cuts, pbts = [], [], [], [], [], [], [], []
    for fy, year in window.iterrows():
        e, b, cut = _core_year(year, config)
        sales, gross = _num(year.get("net_sales")), _num(year.get("gross_profit"))
        if e is not None and b is not None:
            earnings.append(e)
            ebits.append(b)
            cuts.append(cut)
            pbts.append(_num(year.get("net_accounting_profit_loss_before_tax")))
            used.append(fy)
            if sales and sales > 0:
                net_margins.append(e / sales)
        if sales and sales > 0 and gross is not None:
            margins.append(gross / sales)
        detail.append(
            f"{fy}:LN={'' if e is None else round(e / 1e9, 1)};EBIT={'' if b is None else round(b / 1e9, 1)}"
            f";BO_TC={'' if cut is None else round(cut / 1e9, 1)}"
        )
    n = len(used)
    out.update(
        norm_years_used=n,
        norm_years="|".join(used),
        norm_detail=" ".join(detail),
        norm_gross_margin_avg=sum(margins) / len(margins) if margins else None,
        norm_net_margin_avg=sum(net_margins) / len(net_margins) if net_margins else None,
    )
    if n >= int(config["NORM_MIN_YEARS_FULL"]):
        out["norm_status"] = "DU_LICH_SU"
    elif n >= int(config["NORM_MIN_YEARS"]):
        out["norm_status"] = "LICH_SU_NGAN"
    else:
        out["norm_status"] = "THIEU_LICH_SU_CHUAN_HOA"
    if n:
        out["norm_earnings_avg"] = sum(earnings) / n
        out["norm_ebit_avg"] = sum(ebits) / n
        out["norm_financial_removed_avg"] = sum(cuts) / n
        if sum(pbts) > 0:
            out["norm_financial_removed_share"] = sum(cuts) / sum(pbts)
    latest = window.iloc[-1]
    equity, parent = _num(latest.get("owners_equity")), _num(latest.get("attributable_to_parent_company"))
    if equity and equity > 0 and parent is not None:
        out["latest_fy_roe"] = parent / equity
    debt = [_num(latest.get(k)) for k in ("short_term_borrowings", "long_term_borrowings")]
    if equity and equity > 0 and all(d is not None for d in debt):
        out["latest_fy_debt_to_equity"] = sum(debt) / equity
    first_cap, last_cap = _num(window.iloc[0].get("paid_in_capital")), _num(latest.get("paid_in_capital"))
    if first_cap and first_cap > 0 and last_cap is not None:
        out["paid_in_growth_window"] = last_cap / first_cap - 1
    if "proceeds_from_issue_of_shares" in window.columns:
        proceeds = [_num(x) for x in window["proceeds_from_issue_of_shares"]]
        if all(p is not None for p in proceeds):
            out["share_issue_proceeds_window"] = sum(proceeds)
            if equity and equity > 0:
                out["share_issue_proceeds_to_equity"] = sum(proceeds) / equity
    return out


def add_normalized_ratios(row: dict[str, Any]) -> None:
    """Add normalized E/P, EBIT/TEV, P/E and the TTM gross margin to a valuation row (in place)."""
    cap, tev = _num(row.get("market_cap_vnd")), _num(row.get("tev"))
    e, b = _num(row.get("norm_earnings_avg")), _num(row.get("norm_ebit_avg"))
    row["norm_e_p"] = e / cap if e is not None and cap and cap > 0 else None
    row["norm_pe"] = cap / e if e is not None and e > 0 and cap and cap > 0 else None
    row["norm_ebit_tev"] = b / tev if b is not None and tev and tev > 0 else None
    sales, gross = _num(row.get("ttm_net_sales")), _num(row.get("ttm_gross_profit"))
    row["ttm_gross_margin"] = gross / sales if sales and sales > 0 and gross is not None else None
    ttm = _num(row.get("ttm_earnings_parent"))
    row["ttm_to_norm_earnings"] = ttm / e if ttm is not None and e and e > 0 else None


def industry_codes(industries: pd.DataFrame) -> pd.DataFrame:
    """One row per ticker with ICB level 2/3/4 code and name."""
    frame = industries[industries.symbol.notna() & industries.icb_level.isin([2, 3, 4])]
    frame = frame.drop_duplicates(["symbol", "icb_level"], keep="first")
    wide = frame.pivot(index="symbol", columns="icb_level", values=["icb_code", "icb_name"])
    out = pd.DataFrame(index=wide.index)
    for level in (2, 3, 4):
        if ("icb_code", level) in wide.columns:
            codes = wide[("icb_code", level)].astype(str).str.replace(r"\.0$", "", regex=True)
            out[f"icb{level}_code"] = codes.where(codes.eq("nan"), codes.str.zfill(4))
        else:
            out[f"icb{level}_code"] = ""
        out[f"icb{level}_name"] = wide[("icb_name", level)] if ("icb_name", level) in wide.columns else ""
    out.index.name = "ticker"
    return out.reset_index()


def is_cyclical(codes: Iterable[Any], prefixes: list[str]) -> bool:
    values = [str(c) for c in codes if c is not None and str(c) not in ("", "nan")]
    return any(v.startswith(p) for v in values for p in prefixes)


def failed_gates(gate_row: dict[str, Any]) -> list[str]:
    return [name for name, ok in GATE_CHECKS if not ok(gate_row)]


def industry_groups(frame: pd.DataFrame, min_names: int) -> pd.Series:
    """ICB3 group; ICB3 groups with fewer than ``min_names`` rows are merged up to ICB2."""
    icb3 = frame["icb3_name"].fillna("")
    counts = icb3.map(icb3.value_counts())
    small = counts.lt(min_names) | icb3.eq("")
    return icb3.where(~small, frame["icb2_name"].fillna("KHÁC") + " (gộp)")


def rank_normalized(valuations: pd.DataFrame, gate_pass: set[str], gates: pd.DataFrame, config: dict[str, Any]) -> tuple[pd.DataFrame, pd.DataFrame, dict[str, str]]:
    """Return (shortlist, near_miss, reasons) for the V3 ranking. Cyclical labels are NOT used here."""
    reasons: dict[str, str] = {}
    if valuations.empty:
        return pd.DataFrame(), pd.DataFrame(), reasons
    max_pe = float(config["RANK_MAX_NORM_PE"])
    per_industry = int(config["RANK_MAX_PER_INDUSTRY"])
    size = int(config["RANK_SHORTLIST_SIZE"])
    near_size = int(config["RANK_NEAR_MISS_SIZE"])
    v = valuations[valuations.data_status.eq("OK")].copy()
    gate_lookup = gates.set_index("ticker").to_dict("index") if not gates.empty else {}
    v["failed_gates"] = ["|".join(failed_gates(gate_lookup.get(t, {}))) if t not in gate_pass else "" for t in v.ticker]
    ok_hist = v["norm_status"].isin(["DU_LICH_SU", "LICH_SU_NGAN"])
    positive = pd.to_numeric(v["norm_earnings_avg"], errors="coerce").gt(0) & pd.to_numeric(v["norm_ebit_avg"], errors="coerce").gt(0)
    has_ratios = v["norm_e_p"].notna() & v["norm_ebit_tev"].notna()
    elig_flag = v["eligibility_pass"].fillna(False).astype(bool) if "eligibility_pass" in v else True
    scorable = ok_hist & positive & has_ratios & elig_flag
    for row in v[~scorable].itertuples(index=False):
        if row.norm_status not in ("DU_LICH_SU", "LICH_SU_NGAN"):
            reasons[row.ticker] = str(row.norm_status)
        elif not (_num(row.norm_earnings_avg) or 0) > 0 or not (_num(row.norm_ebit_avg) or 0) > 0:
            reasons[row.ticker] = "LN_BINH_QUAN_AM"
        elif not getattr(row, "eligibility_pass", True):
            reasons[row.ticker] = "NOT_ELIGIBLE_" + str(getattr(row, "eligibility_reason", ""))
        else:
            reasons[row.ticker] = "INVALID_NORMALIZED_VALUATION"
    pool = v[scorable].copy()
    if pool.empty:
        return pd.DataFrame(), pd.DataFrame(), reasons
    # Percentiles over every scorable liquid name (gate passers and failers alike), so a failed gate never
    # changes another name's cheapness score.
    pool["pct_norm_e_p"] = pd.to_numeric(pool["norm_e_p"]).rank(pct=True)
    pool["pct_norm_ebit_tev"] = pd.to_numeric(pool["norm_ebit_tev"]).rank(pct=True)
    pool["cheap_score"] = (pool["pct_norm_e_p"] + pool["pct_norm_ebit_tev"]) / 2
    liquidity = pool["median_value_20d_vnd"] if "median_value_20d_vnd" in pool else pool.get("adtv_20d_close_proxy_vnd", 0)
    pool["_liq"] = pd.to_numeric(liquidity, errors="coerce").fillna(0)
    pool = pool.sort_values(["cheap_score", "_liq"], ascending=[False, False]).reset_index(drop=True)
    pool["score_rank"] = range(1, len(pool) + 1)
    chosen, taken, near = [], {}, []
    for row in pool.to_dict("records"):
        t = row["ticker"]
        industry = row.get("icb3_name") or row.get("icb2") or "KHÁC"
        if row["failed_gates"]:
            reason = "TRUOT_CONG:" + row["failed_gates"]
        elif _num(row.get("norm_pe")) is None or _num(row.get("norm_pe")) > max_pe:
            reason = "VUOT_SAN_PE_CHUAN_HOA"
        elif per_industry > 0 and taken.get(industry, 0) >= per_industry:
            reason = "GIOI_HAN_SO_MA_MOI_NGANH"
        elif len(chosen) >= size:
            reason = "NGOAI_TOP_DANH_SACH"
        else:
            taken[industry] = taken.get(industry, 0) + 1
            chosen.append(row)
            continue
        reasons[t] = reason
        row["near_miss_reason"] = reason
        near.append(row)
    shortlist = pd.DataFrame(chosen)
    # Near-miss: the next best scores; a name failing several gates is not "near".
    near_frame = pd.DataFrame(near)
    if not near_frame.empty:
        multi_fail = near_frame["failed_gates"].str.count(r"\|").ge(1) & near_frame["failed_gates"].ne("")
        near_frame = near_frame[~multi_fail].head(near_size).reset_index(drop=True)
    return shortlist, near_frame, reasons


def industry_table(market: pd.DataFrame, liquid: pd.DataFrame, shortlist: set[str], gate_pass: set[str], config: dict[str, Any]) -> pd.DataFrame:
    """One row per industry group.

    ``market``: annual-only metrics for every in-scope name with annual statements (ticker, icb*, norm_*,
    latest_fy_* , latest_fy_gross_margin, latest_fy_to_norm_earnings). ``liquid``: valuation rows of liquid names.
    """
    if market.empty:
        return pd.DataFrame()
    prefixes = config["CYCLICAL_ICB_CODES"]
    m = market.copy()
    m["nhom_nganh"] = industry_groups(m, int(config["INDUSTRY_MIN_NAMES"]))
    m["cap_nganh"] = ["ICB2 (gộp)" if g.endswith("(gộp)") else "ICB3" for g in m["nhom_nganh"]]
    group_of = m.set_index("ticker")["nhom_nganh"].to_dict()
    lq = liquid.copy()
    lq["nhom_nganh"] = lq.ticker.map(group_of)
    hot = float(config["INDUSTRY_HOT_MULTIPLE"])
    rows = []
    for name, g in m.groupby("nhom_nganh"):
        lg = lq[lq.nhom_nganh.eq(name)]
        med = lambda s: _num(pd.to_numeric(s, errors="coerce").median())  # noqa: E731
        gm_now, gm_avg = med(g["latest_fy_gross_margin"]), med(g["norm_gross_margin_avg"])
        if gm_now is None or gm_avg is None or gm_avg <= 0:
            remark = "CHƯA ĐỦ SỐ LIỆU"
        elif gm_now > gm_avg * hot:
            remark = "LỢI NHUẬN CAO HƠN BÌNH THƯỜNG"
        elif gm_now < gm_avg / hot:
            remark = "THẤP HƠN BÌNH THƯỜNG"
        else:
            remark = "BÌNH THƯỜNG"
        pe_ttm = [1 / x for x in pd.to_numeric(lg.get("e_p", pd.Series(dtype=float)), errors="coerce").dropna() if x > 0]
        rows.append(
            {
                "nhom_nganh": name,
                "cap_nganh": g["cap_nganh"].iloc[0],
                "nganh_chu_ky": "CÓ" if any(is_cyclical(r[["icb2_code", "icb3_code", "icb4_code"]], prefixes) for _, r in g.iterrows()) else "",
                "so_ma_co_bctc_nam": int(len(g)),
                "so_ma_thanh_khoan": int(len(lg)),
                "so_ma_qua_6_cong": int(lg.ticker.isin(gate_pass).sum()),
                "so_ma_trong_danh_sach": int(lg.ticker.isin(shortlist).sum()),
                "pe_4_quy_trung_vi": round(float(pd.Series(pe_ttm).median()), 1) if pe_ttm else None,
                "pe_chuan_hoa_trung_vi": _round(med(lg.get("norm_pe", pd.Series(dtype=float))), 1),
                "bien_gop_nam_gan_nhat_trung_vi_%": _pct(gm_now),
                "bien_gop_binh_quan_trung_vi_%": _pct(gm_avg),
                "ln_nam_gan_nhat_tren_binh_quan_trung_vi": _round(med(g["latest_fy_to_norm_earnings"]), 2),
                "roe_nam_gan_nhat_trung_vi_%": _pct(med(g["latest_fy_roe"])),
                "no_vay_tren_von_chu_trung_vi": _round(med(g["latest_fy_debt_to_equity"]), 2),
                "nhan_xet": remark,
            }
        )
    return pd.DataFrame(rows).sort_values(["nganh_chu_ky", "nhom_nganh"], ascending=[False, True]).reset_index(drop=True)


def market_row(ticker: str, rows: pd.DataFrame, as_of: str, config: dict[str, Any]) -> dict[str, Any]:
    """Annual-only metrics for the industry table (no price needed)."""
    metrics = normalized_metrics(rows, as_of, config)
    table = _year_table(rows, as_of)
    out = {"ticker": ticker, **metrics, "latest_fy": "", "latest_fy_gross_margin": None, "latest_fy_to_norm_earnings": None}
    if not table.empty:
        latest = table.iloc[-1]
        out["latest_fy"] = table.index[-1]
        sales, gross = _num(latest.get("net_sales")), _num(latest.get("gross_profit"))
        if sales and sales > 0 and gross is not None:
            out["latest_fy_gross_margin"] = gross / sales
        e, _, _ = _core_year(latest, config)
        avg = _num(metrics["norm_earnings_avg"])
        if e is not None and avg and avg > 0:
            out["latest_fy_to_norm_earnings"] = e / avg
    return out


def industry_estimate(row: dict[str, Any], industry_net_margin: float | None) -> dict[str, Any]:
    """Reference-only estimate for a short-history name: TTM sales x industry median average net margin.

    Never used for ranking (data_status ESTIMATED_FROM_INDUSTRY).
    """
    sales, cap = _num(row.get("ttm_net_sales")), _num(row.get("market_cap_vnd"))
    if sales is None or sales <= 0 or industry_net_margin is None or not cap:
        return {"uoc_ln_theo_nganh": None, "uoc_pe_theo_nganh": None, "data_status": "MISSING_DATA"}
    est = sales * industry_net_margin
    return {
        "uoc_ln_theo_nganh": est,
        "uoc_pe_theo_nganh": cap / est if est > 0 else None,
        "data_status": "ESTIMATED_FROM_INDUSTRY",
    }


def _round(value: float | None, digits: int) -> float | None:
    return None if value is None else round(value, digits)


def _pct(value: float | None) -> float | None:
    return None if value is None else round(100 * value, 1)
