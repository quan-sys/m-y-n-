"""Current E/P and EBIT/TEV for one ticker.

This is the per-ticker logic of the reviewed 2026-10-29 run
(archive/runs/2026-10-29/build_current_shortlist.py), moved into a function.
Formulas are imported from the existing modules and are NOT changed:
EBIT_PROXY_VAS = TTM(PBT) + TTM(|interest expenses|), TEV = cap + short debt + long debt - cash
(+ minority when explicit), E/P uses earnings attributable to the parent company.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

import pandas as pd

from scripts import build_sprint5_valuation as v
from scripts import build_sprint9_3_historical_valuation as h
from src.data.finance_client import normalize_financial_statement

FLAG_ITEMS = ("financial_income", "net_other_income_expenses")
PAID_IN_CAPITAL_ITEM = "paid_in_capital"


@dataclass
class ManualInputs:
    """Owner-verified corrections. Each row only applies once its ``available_from`` has passed."""

    publication_dates: dict[str, list[dict[str, Any]]] = field(default_factory=dict)
    share_overrides: list[dict[str, Any]] = field(default_factory=list)
    statement_supplements: pd.DataFrame = field(default_factory=pd.DataFrame)
    cumulative_supplements: pd.DataFrame = field(default_factory=pd.DataFrame)


@dataclass
class ValuationOutcome:
    row: dict[str, Any]
    restatements: list[dict[str, Any]]


def _normalize_quarterly(raw: pd.DataFrame, ticker: str, statement_type: str, source: str, as_of: str, row: dict) -> pd.DataFrame:
    frame = normalize_financial_statement(
        raw, ticker=ticker, statement_type=statement_type, company_type="NON_FINANCIAL", source=source, as_of=as_of
    )
    if frame.empty:
        # Some public tables reuse identifiers on unrelated sub-items; valuation needs only these items.
        # Keep the raw table unchanged and still reject any ambiguity in a required item.
        if statement_type == "INCOME_STATEMENT":
            needed = [v.PBT_ITEM, v.INTEREST_ITEM, v.EARNINGS_ITEM, *FLAG_ITEMS]
        else:
            needed = [v.SHORT_DEBT_ITEM, v.LONG_DEBT_ITEM, v.CASH_ITEM, v.MINORITY_ITEM, PAID_IN_CAPITAL_ITEM]
        required_raw = raw[raw.item_id.isin(needed)].copy()
        frame = normalize_financial_statement(
            required_raw,
            ticker=ticker,
            statement_type=statement_type,
            company_type="NON_FINANCIAL",
            source=source + "_required_valuation_items",
            as_of=as_of,
        )
        if not frame.empty:
            row["normalization_scope_note"] = (
                "Required valuation items normalized; unrelated duplicate identifiers retained in raw response."
            )
    if frame.empty:
        raise ValueError("AMBIGUOUS_OR_EMPTY_NORMALIZED_STATEMENT:" + statement_type)
    return frame


def _apply_publication_dates(frame: pd.DataFrame, entries: list[dict[str, Any]], as_of: str) -> pd.DataFrame:
    frame = frame.copy()
    frame["publication_date_status"] = "DEFAULT_PROJECT_LAG"
    for entry in entries:
        if entry["published_date"] <= as_of:
            mask = frame.report_period.eq(entry["report_period"])
            frame.loc[mask, "available_from"] = entry["published_date"]
            frame.loc[mask, "publication_date_status"] = entry["date_status"]
    return frame


def _sum_items(frame: pd.DataFrame, periods: list[str], item_id: str) -> float | None:
    rows = frame.loc[frame.report_period.isin(periods) & frame.item_id.eq(item_id)]
    if rows.report_period.nunique() != len(periods) or rows.report_period.duplicated().any():
        return None
    values = pd.to_numeric(rows.value, errors="coerce")
    if values.isna().any():
        return None
    return float(values.sum())


def _previous_quarters(latest: str, count: int, skip: int = 0) -> list[str]:
    year, quarter = int(latest[:4]), int(latest[-1])
    out: list[str] = []
    for index in range(skip + count):
        if index >= skip:
            out.append(f"{year}Q{quarter}")
        quarter -= 1
        if quarter == 0:
            year, quarter = year - 1, 4
    return out


def value_ticker(
    *,
    ticker: str,
    income_raw: pd.DataFrame,
    balance_raw: pd.DataFrame,
    statement_source: str,
    price_vnd: Any,
    provider_shares: Any,
    as_of: str,
    archive_quarterly: pd.DataFrame,
    interest_overrides: Any,
    manual: ManualInputs,
) -> ValuationOutcome:
    """Compute valuation inputs for one ticker. Raises ValueError with a reason when data is unusable."""
    row: dict[str, Any] = {}
    restatements: list[dict[str, Any]] = []
    fresh = []
    pub_entries = manual.publication_dates.get(ticker, [])
    for raw, statement_type in ((income_raw, "INCOME_STATEMENT"), (balance_raw, "BALANCE_SHEET")):
        frame = _normalize_quarterly(raw, ticker, statement_type, statement_source, as_of, row)
        fresh.append(_apply_publication_dates(frame, pub_entries, as_of))
    fresh = pd.concat(fresh, ignore_index=True)

    official = manual.statement_supplements
    if not official.empty:
        official = official[official.ticker.eq(ticker) & official.available_from.le(as_of)].copy()
        if not official.empty:
            fresh = pd.concat([fresh, official], ignore_index=True).drop_duplicates(
                ["statement_type", "report_period", "item_id"], keep="last"
            )
            row["official_supplement_used"] = True
            row["official_supplement_source"] = "|".join(official.source.unique())

    old = archive_quarterly[
        archive_quarterly.ticker.eq(ticker) & archive_quarterly.statement_type.isin(["INCOME_STATEMENT", "BALANCE_SHEET"])
    ].copy()
    check = old.merge(fresh, on=["statement_type", "report_period", "item_id"], suffixes=("_old", "_new"))
    for item in check.itertuples(index=False):
        a, b = v.integer_value(item.value_old), v.integer_value(item.value_new)
        if a is not None and b is not None and abs(a - b) > 1:
            restatements.append(
                {
                    "ticker": ticker,
                    "statement_type": item.statement_type,
                    "report_period": item.report_period,
                    "item_id": item.item_id,
                    "old_value": a,
                    "new_value": b,
                    "source": "archive_vs_live_VCI",
                    "as_of": as_of,
                    "data_status": "RESTATED_OR_RECLASSIFIED",
                }
            )
    combined = pd.concat([old, fresh], ignore_index=True).drop_duplicates(
        ["statement_type", "report_period", "item_id"], keep="last"
    )
    inc = combined[combined.statement_type.eq("INCOME_STATEMENT")]
    bal = combined[combined.statement_type.eq("BALANCE_SHEET")]
    window = v.select_ttm_window(inc, as_of, [v.PBT_ITEM, v.INTEREST_ITEM, v.EARNINGS_ITEM])
    if not window.complete:
        raise ValueError("INCOMPLETE_TTM:" + str(window.missing_periods) + str(window.duplicate_entries))
    pbt = v.item_series(inc, v.PBT_ITEM, window.periods)
    interest = v.item_series(inc, v.INTEREST_ITEM, window.periods)
    earn = v.item_series(inc, v.EARNINGS_ITEM, window.periods)
    if not (pbt.complete and interest.complete and earn.complete):
        raise ValueError("TTM_ITEMS_MISSING")
    hi = inc.assign(quarter=inc.report_period)
    ttm_pbt = h._sum_item(hi, window.periods, v.PBT_ITEM)
    ttm_interest = h._sum_item(hi, window.periods, v.INTEREST_ITEM, absolute=True, interest_overrides=interest_overrides)
    earnings = sum(earn.values)

    # Exact trailing-twelve-month sum from a verified official cumulative total (e.g. 9M) plus the
    # real quarters of the previous year. Never guess how a cumulative restatement splits by quarter.
    cumulative = manual.cumulative_supplements
    latest = window.periods[0]
    if not cumulative.empty:
        cumulative = cumulative[cumulative.ticker.eq(ticker) & cumulative.available_from.le(as_of)]
        year, quarter = latest[:4], int(latest[-1])
        cumulative = cumulative[cumulative.period.eq(f"{year}M{quarter * 3}")]
        if not cumulative.empty:
            cv = cumulative.set_index("item_id").value.map(v.integer_value).to_dict()
            required = {v.PBT_ITEM, v.INTEREST_ITEM, v.EARNINGS_ITEM}
            if not required.issubset(cv) or any(cv[k] is None for k in required):
                raise ValueError("INCOMPLETE_VERIFIED_CUMULATIVE_SUPPLEMENT")
            prior = [p for p in window.periods if not p.startswith(year)]
            row["original_quarterly_sum_pbt"] = ttm_pbt
            row["original_quarterly_sum_parent_earnings"] = earnings
            ttm_pbt = cv[v.PBT_ITEM] + h._sum_item(hi, prior, v.PBT_ITEM)
            ttm_interest = abs(cv[v.INTEREST_ITEM]) + h._sum_item(
                hi, prior, v.INTEREST_ITEM, absolute=True, interest_overrides=interest_overrides
            )
            earnings = cv[v.EARNINGS_ITEM] + h._sum_item(hi, prior, v.EARNINGS_ITEM)
            row["ttm_source_basis"] = f"VERIFIED_OFFICIAL_{year}M{quarter * 3}_PLUS_REAL_PREVIOUS_QUARTERS"
            row["cumulative_restatement_pbt_delta"] = ttm_pbt - row["original_quarterly_sum_pbt"]
            row["cumulative_restatement_parent_earnings_delta"] = earnings - row["original_quarterly_sum_parent_earnings"]

    ebit = ttm_pbt + ttm_interest
    row["interest_override_applied"] = "|".join(h._interest_override_keys(ticker, window.periods, interest_overrides))
    stock_q = v.latest_eligible_quarter(bal, as_of)
    if stock_q != latest:
        raise ValueError("INCOME_BALANCE_QUARTER_MISMATCH:" + str(latest) + "|" + str(stock_q))
    comps = {
        name: v.component_value(bal, item, stock_q)
        for name, item in [
            ("short_debt", v.SHORT_DEBT_ITEM),
            ("long_debt", v.LONG_DEBT_ITEM),
            ("cash", v.CASH_ITEM),
            ("minority", v.MINORITY_ITEM),
        ]
    }
    price = v.integer_value(price_vnd)
    shares = v.integer_value(provider_shares)
    row["provider_outstanding_shares"] = shares
    row["shares_source"] = "vnstock_KBS_Company_overview"
    for override in manual.share_overrides:
        if override["ticker"] == ticker and override["available_from"] <= as_of:
            shares = v.integer_value(override["outstanding_shares"])
            row["shares_source"] = override["source"]
            row["shares_override_applied"] = True
    if price is None or price <= 0 or shares is None or shares <= 0:
        raise ValueError("INVALID_PRICE_OR_SHARES")
    cap = price * shares
    tev = v.calculate_tev(cap, comps["short_debt"][0], comps["long_debt"][0], comps["cash"][0], comps["minority"][0])
    er = v.ebit_tev_exclusion_reason(ebit, tev.value)
    pr = v.ep_exclusion_reason(earnings, cap)

    # Inputs used only by red flags (never by the ranking).
    flag_inc = combined[combined.statement_type.eq("INCOME_STATEMENT")]
    prior_periods = _previous_quarters(latest, 4, skip=4)
    paid_in = bal.loc[bal.report_period.eq(stock_q) & bal.item_id.eq(PAID_IN_CAPITAL_ITEM), "value"]
    row.update(
        quarter=latest,
        stock_quarter=stock_q,
        ttm_quarters="|".join(window.periods),
        ttm_pbt=ttm_pbt,
        ttm_interest=ttm_interest,
        ebit_proxy_vas=ebit,
        ttm_earnings_parent=earnings,
        market_cap_vnd=cap,
        market_cap_status="OK",
        price_confidence="OK",
        shares_observed_as_of=as_of,
        price_vnd=price,
        shares_outstanding=shares,
        short_debt_vnd=comps["short_debt"][0],
        long_debt_vnd=comps["long_debt"][0],
        cash_vnd=comps["cash"][0],
        minority_vnd=comps["minority"][0],
        minority_treatment=tev.minority_treatment,
        tev=tev.value,
        tev_status=tev.status,
        ebit_tev=ebit / tev.value if not er else "",
        e_p=earnings / cap if not pr else "",
        ebit_tev_eligible=not bool(er),
        e_p_eligible=not bool(pr),
        ebit_tev_exclusion_reason=er,
        e_p_exclusion_reason=pr,
        valuation_status="OK" if tev.status == "OK" else "MISSING_DATA",
        latest_quarter_earnings_parent=float(earn.values[0]),
        prior_ttm_earnings_parent=_sum_items(flag_inc, prior_periods, v.EARNINGS_ITEM),
        ttm_financial_income=_sum_items(flag_inc, window.periods, "financial_income"),
        ttm_net_other_income=_sum_items(flag_inc, window.periods, "net_other_income_expenses"),
        ttm_net_sales=_sum_items(flag_inc, window.periods, "net_sales"),
        ttm_gross_profit=_sum_items(flag_inc, window.periods, "gross_profit"),
        paid_in_capital_vnd=float(paid_in.iloc[0]) if len(paid_in) == 1 and pd.notna(paid_in.iloc[0]) else None,
    )
    return ValuationOutcome(row=row, restatements=restatements)
