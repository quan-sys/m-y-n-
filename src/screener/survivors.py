"""Shared Step 1 survivor loader and ticker-set consistency guard (DEF-6)."""

from __future__ import annotations

from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_SURVIVORS_PATH = ROOT / "data" / "screener" / "step1_survivors.csv"


def load_survivors_checked(path: Path = DEFAULT_SURVIVORS_PATH) -> pd.DataFrame:
    """Read step1_survivors.csv without asserting any expected population size."""
    try:
        frame = pd.read_csv(path, skip_blank_lines=False)
    except pd.errors.EmptyDataError as exc:
        raise ValueError("survivor input is empty") from exc
    if "ticker" not in frame.columns:
        raise ValueError("survivor input is missing ticker")
    if frame.empty:
        raise ValueError("survivor input is empty")
    frame = frame.copy()
    frame["ticker"] = frame["ticker"].fillna("").astype(str).str.strip().str.upper()
    empty_indexes = frame.index[frame["ticker"].eq("")].tolist()
    if empty_indexes:
        raise ValueError(f"survivor input has empty ticker at row index {empty_indexes[0]}")
    duplicates = sorted(frame.loc[frame["ticker"].duplicated(), "ticker"].unique())
    if duplicates:
        raise ValueError(f"survivor input has duplicate tickers: {duplicates}")
    return frame


def assert_matches_survivors(
    frame: pd.DataFrame, survivors: pd.DataFrame, label: str
) -> None:
    """Raise AssertionError unless frame's ticker set equals survivors'."""
    survivor_tickers = frozenset(
        survivors["ticker"].astype(str).str.strip().str.upper()
    )
    if "ticker" not in frame.columns:
        raise AssertionError(
            f"{label}: missing={sorted(survivor_tickers)}; extra=[]; output has no ticker column"
        )
    tickers = frame["ticker"].astype(str).str.strip().str.upper()
    output_tickers = frozenset(tickers)
    missing = sorted(survivor_tickers - output_tickers)
    extra = sorted(output_tickers - survivor_tickers)
    duplicates = sorted(tickers[tickers.duplicated()].unique())
    if duplicates:
        raise AssertionError(
            f"{label}: missing={missing}; extra={extra}; duplicated={duplicates}"
        )
    if output_tickers != survivor_tickers:
        raise AssertionError(f"{label}: missing={missing}; extra={extra}")
