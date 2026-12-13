"""Six annual quality gates, recomputed at the run date with the existing repository functions.

Fresh annual statements (when fetched) are merged over the archived annual point-in-time table so
that gates needing long history (Franchise Power) still have enough years. A changed historical
value is kept as the fresh value and logged as a restatement.
"""
from __future__ import annotations

from typing import Any

import pandas as pd

from scripts import build_sprint9_4b_annual_pit as annual_pit
from scripts import build_sprint9_4c_gates_as_of as g

KEY = ["ticker", "fiscal_year", "statement_type", "item_id"]
CFO_ITEM = "net_cash_inflows_outflows_from_operating_activities"
NPAT_ITEM = "net_profit_loss_after_tax"


def fresh_annual_rows(statement_frames: dict[str, pd.DataFrame]) -> pd.DataFrame:
    """Normalized annual frames {income_statement, balance_sheet, cash_flow} -> annual PIT rows."""
    return annual_pit.select_required_item_rows(statement_frames)


def merge_annual(archive: pd.DataFrame, fresh: pd.DataFrame, as_of: str) -> tuple[pd.DataFrame, list[dict[str, Any]]]:
    archive = archive.copy()
    archive["fiscal_year"] = archive["fiscal_year"].astype(str)
    if fresh.empty:
        return archive, []
    fresh = fresh.copy()
    fresh["fiscal_year"] = fresh["fiscal_year"].astype(str)
    both = archive.merge(fresh, on=KEY, suffixes=("_old", "_new"))
    restatements = []
    for row in both.itertuples(index=False):
        old, new = pd.to_numeric(row.value_old, errors="coerce"), pd.to_numeric(row.value_new, errors="coerce")
        if pd.notna(old) and pd.notna(new) and abs(old - new) > 1:
            restatements.append(
                {
                    "ticker": row.ticker,
                    "statement_type": row.statement_type,
                    "report_period": row.fiscal_year,
                    "item_id": row.item_id,
                    "old_value": old,
                    "new_value": new,
                    "source": "archive_annual_vs_live_VCI",
                    "as_of": as_of,
                    "data_status": "RESTATED_OR_RECLASSIFIED",
                }
            )
    merged = pd.concat([archive, fresh], ignore_index=True).drop_duplicates(KEY, keep="last")
    return merged.sort_values(KEY, kind="stable").reset_index(drop=True), restatements


def compute_gates(annual: pd.DataFrame, tickers: set[str], as_of: str, source: str) -> pd.DataFrame:
    """Same calculation as archive/runs/2026-10-29/compute_annual_gates.py."""
    rows = annual[annual.ticker.isin(tickers)].copy()
    cfg = g.load_config()
    records = []
    for ticker, ticker_rows in rows.groupby("ticker"):
        s = g.select_as_of_annuals(ticker_rows, as_of)
        step, _inputs, fscore, fsstatus, rocyrs, rocmean, margin, frstatus = g._calculate_selection(s, config=cfg)
        d = step["DISTRESS"]
        records.append(
            {
                "ticker": ticker,
                "evaluation_date": as_of,
                "annual_n": s.annual_n,
                "annual_n_minus_1": s.annual_n_minus_1,
                "sta": step["STA"].value,
                "sta_status": g._result_status(step["STA"], s.pair_reason),
                "snoa": step["SNOA"].value,
                "snoa_status": g._result_status(step["SNOA"], s.pair_reason),
                "m_score": step["M_SCORE"].value,
                "m_score_status": g._result_status(step["M_SCORE"], s.pair_reason),
                "distress_status": "SCORED" if d.is_sufficient else "UNSCORED_" + str(d.reason),
                "distress_high_risk": d.high_risk,
                "fscore_status": fsstatus,
                "fscore_total": None if fscore is None else fscore["F_SCORE_POINTS"],
                "franchise_status": frstatus,
                "franchise_roc_years": rocyrs,
                "franchise_roc_mean": rocmean,
                "franchise_margin_stability": margin,
                "source": source,
                "as_of": as_of,
                "data_status": "OK",
            }
        )
    if not records:
        return pd.DataFrame(columns=["ticker", "annual_gates_pass"])
    out = g.apply_within_date_percentiles(pd.DataFrame(records), cfg)
    out["annual_gates_pass"] = [g._all_six_pass(r) for r in out.itertuples(index=False)]
    return out


def latest_annual_cash_check(annual: pd.DataFrame, ticker: str, as_of: str) -> dict[str, Any]:
    """CFO and NPAT of the latest fiscal year already public at ``as_of`` (for the DONG_TIEN_YEU flag)."""
    rows = annual[
        annual.ticker.eq(ticker)
        & annual.item_id.isin([CFO_ITEM, NPAT_ITEM])
        & annual.available_from.astype(str).le(as_of)
    ]
    if rows.empty:
        return {"annual_cfo": None, "annual_npat": None, "annual_cash_year": ""}
    year = rows.fiscal_year.astype(str).max()
    latest = rows[rows.fiscal_year.astype(str).eq(year)].set_index("item_id")["value"]
    return {
        "annual_cfo": pd.to_numeric(latest.get(CFO_ITEM), errors="coerce"),
        "annual_npat": pd.to_numeric(latest.get(NPAT_ITEM), errors="coerce"),
        "annual_cash_year": year,
    }
