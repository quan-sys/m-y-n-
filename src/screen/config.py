"""Load config/screen.yaml. Every threshold of the lean screener lives there."""
from __future__ import annotations

from pathlib import Path
from typing import Any

from src.screener.step1_pipeline import load_simple_config

ROOT = Path(__file__).resolve().parents[2]
SCREEN_CONFIG_PATH = ROOT / "config" / "screen.yaml"

LIST_KEYS = ("EXCHANGES", "FINANCIAL_ICB2_EXCLUDED", "EXCLUDED_BY_USER", "CYCLICAL_ICB_CODES")
REQUIRED_KEYS = (
    *LIST_KEYS,
    "LIQ_WINDOW_SESSIONS",
    "LIQ_MIN_MEDIAN_VALUE_VND",
    "LIQ_MIN_ACTIVE_SESSIONS",
    "LIQ_MAX_QUOTE_STALENESS_DAYS",
    "FETCH_PACING_SECONDS",
    "FETCH_STATEMENT_MAX_AGE_DAYS",
    "FETCH_PRICE_HISTORY_DAYS",
    "FLAG_PE_TOO_LOW_EP",
    "FLAG_SHARE_VS_PAID_IN_TOLERANCE",
    "FLAG_PAR_VALUE_VND",
    "FLAG_EARNINGS_SPIKE_MULTIPLE",
    "FLAG_NON_CORE_SHARE_OF_PBT",
    "FLAG_WEAK_CFO_TO_NPAT",
    "FLAG_PRICE_DROP_12M",
    "FLAG_PRICE_MIN_VND",
    "FLAG_PRICE_MAX_VND",
    "RANK_MODE",
    "NORM_YEARS",
    "NORM_MIN_YEARS_FULL",
    "NORM_MIN_YEARS",
    "NORM_TAX_RATE",
    "NORM_FINANCIAL_INCOME",
    "NORM_CASH_YIELD_CAP",
    "RANK_MAX_NORM_PE",
    "RANK_MAX_PER_INDUSTRY",
    "RANK_SHORTLIST_SIZE",
    "RANK_NEAR_MISS_SIZE",
    "FLAG_PEAK_MARGIN_MULTIPLE",
    "FLAG_PEAK_MARGIN_MIN_POINTS",
    "FLAG_TTM_VS_NORM_MULTIPLE",
    "FLAG_DILUTION_5Y",
    "FLAG_DILUTION_MIN_PROCEEDS_TO_EQUITY",
    "INDUSTRY_MIN_NAMES",
    "INDUSTRY_HOT_MULTIPLE",
    "INDUSTRY_TABLE_SCOPE",
    "FETCH_ANNUAL_MAX_AGE_DAYS",
    "TRACK_H1_WORST_MSCORE_PCT",
    "TRACK_START",
    "TRACK_MAX_API_ERROR_SHARE",
    "TRACK_MAX_MISSING_SHARE",
    "TRACK_MIN_RUNS",
    "TRACK_MIN_WIN_RATE",
)


def load_screen_config(path: str | Path = SCREEN_CONFIG_PATH) -> dict[str, Any]:
    values = load_simple_config(path)
    missing = [key for key in REQUIRED_KEYS if key not in values]
    if missing:
        raise ValueError(f"{path} is missing keys: {missing}")
    for key in LIST_KEYS:
        raw = values[key]
        values[key] = [part.strip() for part in str(raw).split(",") if part.strip()]
    if values["RANK_MODE"] not in ("NORMALIZED_V3", "TTM_V2"):
        raise ValueError(f"RANK_MODE must be NORMALIZED_V3 or TTM_V2, got {values['RANK_MODE']!r}")
    if values["NORM_FINANCIAL_INCOME"] not in ("TRAN_TIEN_GUI", "GIU_NGUYEN"):
        raise ValueError(f"NORM_FINANCIAL_INCOME must be TRAN_TIEN_GUI or GIU_NGUYEN, got {values['NORM_FINANCIAL_INCOME']!r}")
    if values["INDUSTRY_TABLE_SCOPE"] not in ("ALL_IN_SCOPE", "LIQUID"):
        raise ValueError(f"INDUSTRY_TABLE_SCOPE must be ALL_IN_SCOPE or LIQUID, got {values['INDUSTRY_TABLE_SCOPE']!r}")
    return values
