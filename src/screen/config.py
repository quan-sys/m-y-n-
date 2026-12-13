"""Load config/screen.yaml. Every threshold of the lean screener lives there."""
from __future__ import annotations

from pathlib import Path
from typing import Any

from src.screener.step1_pipeline import load_simple_config

ROOT = Path(__file__).resolve().parents[2]
SCREEN_CONFIG_PATH = ROOT / "config" / "screen.yaml"

LIST_KEYS = ("EXCHANGES", "FINANCIAL_ICB2_EXCLUDED", "EXCLUDED_BY_USER")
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
)


def load_screen_config(path: str | Path = SCREEN_CONFIG_PATH) -> dict[str, Any]:
    values = load_simple_config(path)
    missing = [key for key in REQUIRED_KEYS if key not in values]
    if missing:
        raise ValueError(f"{path} is missing keys: {missing}")
    for key in LIST_KEYS:
        raw = values[key]
        values[key] = [part.strip() for part in str(raw).split(",") if part.strip()]
    return values
