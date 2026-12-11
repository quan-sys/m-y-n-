"""Unit tests for SPEC_SPRINT_8D (DEF-3, DEF-5, 8D-3) and post-audit hardening fixes."""

from __future__ import annotations

import re
from datetime import date, datetime, timezone
from pathlib import Path

import pandas as pd
import pytest

from scripts.audit_sprint6_readiness import (
    CRITERION7_MISSING_INPUT,
    CRITERION7_NO_SHARE_INCREASE_CASH,
    CRITERION7_SCORE_0,
    CRITERION7_SCORE_1,
    CRITERION7_SHARE_INCREASE_NO_CASH,
    classify_criterion7_branch,
)
from scripts.build_forward_test_measurement import BENCHMARK_TICKER, build_measurement
from scripts.build_sprint5_valuation import (
    calculate_ebit_proxy_vas,
    load_interest_sign_overrides,
)
from scripts.build_sprint6_fscore import compute_ticker, criterion7_score
from scripts.build_sprint8a3b_treasury_bound import build_treasury_bounds
from src.common.config import DEFAULT_CONFIG_PATH, load_screener_config

ROOT = Path(__file__).resolve().parents[1]


def _make_annual_frames(rev_n: float = 120.0, rev_n1: float = 100.0) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    def rows(statement_type: str, entries: list[tuple[str, str, float]]) -> pd.DataFrame:
        return pd.DataFrame(
            [
                {
                    "ticker": "AAA",
                    "statement_type": statement_type,
                    "period": "year",
                    "report_period": period,
                    "period_end": f"{period}-12-31",
                    "available_from": f"{int(period) + 1}-03-31",
                    "item_id": item_id,
                    "value": value,
                    "data_status": "OK",
                }
                for item_id, period, value in entries
            ]
        )

    income = rows(
        "INCOME_STATEMENT",
        [
            ("net_profit_loss_after_tax", "2025", 20.0),
            ("net_profit_loss_after_tax", "2024", 10.0),
            ("attributable_to_parent_company", "2025", 18.0),
            ("net_sales", "2025", rev_n),
            ("net_sales", "2024", rev_n1),
            ("gross_profit", "2025", 40.0),
            ("gross_profit", "2024", 30.0),
        ],
    )
    balance = rows(
        "BALANCE_SHEET",
        [
            ("total_assets", "2025", 110.0),
            ("total_assets", "2024", 100.0),
            ("total_assets", "2023", 100.0),
            ("long_term_borrowings", "2025", 10.0),
            ("long_term_borrowings", "2024", 20.0),
            ("current_assets", "2025", 60.0),
            ("current_assets", "2024", 50.0),
            ("current_liabilities", "2025", 20.0),
            ("current_liabilities", "2024", 25.0),
            ("common_shares", "2025", 100.0),
            ("common_shares", "2024", 100.0),
        ],
    )
    cash_flow = rows(
        "CASH_FLOW",
        [
            ("net_cash_inflows_outflows_from_operating_activities", "2025", 25.0),
            ("proceeds_from_issue_of_shares", "2025", 0.0),
        ],
    )
    return income, balance, cash_flow


# --- 8D-1 (DEF-3): Criterion 9 non-positive revenue guards ---


def test_8d1_criterion9_unscored_on_non_positive_revenue_n_minus_1() -> None:
    income, balance, cash_flow = _make_annual_frames(rev_n=120.0, rev_n1=-50.0)
    row, results, _ = compute_ticker(
        {"ticker": "AAA", "exchange": "HOSE", "icb2": "TEST", "annual_n": 2025, "annual_n_minus_1": 2024},
        income,
        balance,
        cash_flow,
    )
    assert row["non_positive_revenue_n_minus_1"] is True
    assert row["non_positive_revenue_n"] is False
    assert results[9].result is None
    assert "REVENUE_N_MINUS_1_NON_POSITIVE" in results[9].flag


def test_8d1_criterion9_unscored_on_non_positive_revenue_n() -> None:
    income, balance, cash_flow = _make_annual_frames(rev_n=0.0, rev_n1=100.0)
    row, results, _ = compute_ticker(
        {"ticker": "AAA", "exchange": "HOSE", "icb2": "TEST", "annual_n": 2025, "annual_n_minus_1": 2024},
        income,
        balance,
        cash_flow,
    )
    assert row["non_positive_revenue_n"] is True
    assert results[9].result is None
    assert "REVENUE_N_NON_POSITIVE" in results[9].flag


def test_8d1_criterion9_unchanged_when_both_revenues_positive() -> None:
    income, balance, cash_flow = _make_annual_frames(rev_n=120.0, rev_n1=100.0)
    row, results, _ = compute_ticker(
        {"ticker": "AAA", "exchange": "HOSE", "icb2": "TEST", "annual_n": 2025, "annual_n_minus_1": 2024},
        income,
        balance,
        cash_flow,
    )
    assert row["non_positive_revenue_n"] is False
    assert row["non_positive_revenue_n_minus_1"] is False
    assert results[9].result == 1
    assert results[9].flag == ""


# --- 8D-2 (DEF-5): Criterion 7 1% materiality threshold ---


@pytest.mark.parametrize(
    ("common_n", "common_n1", "proceeds_n", "expected_branch", "expected_outcome", "expected_score"),
    [
        # Both just above 1% -> SCORE_0
        (101.1, 100.0, 1.02, CRITERION7_SCORE_0, "SCORES_0", 0),
        # Both just below 1% -> SCORE_1 (immaterial on both sides)
        (100.9, 100.0, 0.99, CRITERION7_SCORE_1, "SCORES_1", 1),
        # Share increase > 1%, proceeds <= 1% -> SHARE_INCREASE_NO_CASH_SUSPECTED (bonus/stock div shape)
        (120.0, 100.0, 1.0, CRITERION7_SHARE_INCREASE_NO_CASH, "UNSCORED", None),
        # Share increase <= 1%, proceeds > 1% -> fourth branch SCORE_0
        (100.5, 100.0, 2.0, CRITERION7_SCORE_0, CRITERION7_NO_SHARE_INCREASE_CASH, 0),
        # Boundary: exactly 1.0% on BOTH sides is IMMATERIAL (strictly greater-than) -> SCORE_1
        (101.0, 100.0, 1.01, CRITERION7_SCORE_1, "SCORES_1", 1),
    ],
)
def test_8d2_criterion7_materiality_branches_and_exact_boundary(
    common_n: float,
    common_n1: float,
    proceeds_n: float,
    expected_branch: str,
    expected_outcome: str,
    expected_score: int | None,
) -> None:
    branch, outcome, _ = classify_criterion7_branch(common_n, common_n1, proceeds_n)
    scored, score_branch, ratio = criterion7_score(common_n, common_n1, proceeds_n)
    assert branch == expected_branch
    assert outcome == expected_outcome
    assert score_branch == expected_branch
    assert scored.result == expected_score
    assert ratio == pytest.approx(proceeds_n / common_n)


def test_8d2_criterion7_zero_or_missing_denominator_stays_missing_input_unscored() -> None:
    for args in ((0.0, 100.0, 5.0), (100.0, 0.0, 5.0), (None, 100.0, 5.0), (100.0, None, 5.0)):
        branch, outcome, flag = classify_criterion7_branch(*args)
        assert branch == CRITERION7_MISSING_INPUT
        assert outcome == "UNSCORED"
        assert flag != ""


# --- 8D-3 & Config locks ---


def test_8d_config_locks_and_native_bool_types() -> None:
    config = load_screener_config(DEFAULT_CONFIG_PATH)
    assert config["CRITERION_7_MATERIALITY_PCT"] == 0.01
    assert config["SECTOR_REJECT_RATIO_REVIEW_THRESHOLD"] == 2.0
    assert config["DISTRESS_REQUIRE_HOSE_WARNING"] is False
    assert "NET_DEBT_EBITDA_CAP" not in config


def test_8d3_no_hardcoded_numeric_literal_on_review_flag_line() -> None:
    text = (ROOT / "src" / "screener" / "step1_pipeline.py").read_text(encoding="utf-8")
    review_lines = [line for line in text.splitlines() if '"review_flag":' in line]
    assert len(review_lines) == 1
    assert not re.search(r"\d", review_lines[0]), f"Numeric literal found: {review_lines[0]}"


# --- Post-audit fixes: Sprint 5 overrides, FT11 cash-drag, 8A-3B raw_close ---


def test_sprint5_verified_interest_sign_override_subtracts_waived_interest(tmp_path: Path) -> None:
    overrides_csv = tmp_path / "overrides.csv"
    overrides_csv.write_text(
        "ticker,quarter,raw_interest_expenses,override_action,status,evidence_url,published_date,recorded_at,note\n"
        "HAG,2026Q1,582851166000.0,SUBTRACT,VERIFIED_INCOME,https://example.com,2026-04-30,2026-07-29,waived\n"
        "ADS,2020Q4,29395788353.0,ABS,UNVERIFIED,,,2026-07-29,\n",
        encoding="utf-8",
    )
    verified = load_interest_sign_overrides(overrides_csv)
    assert verified == {("HAG", "2026Q1")}
    # 3 normal negative interest quarters (-100 each) + 1 verified waiver (+500)
    ttm_pbt, ttm_interest, ebit = calculate_ebit_proxy_vas(
        (1000, 1000, 1000, 1000),
        (-100, -100, -100, 500),
        subtract_mask=(False, False, False, True),
    )
    assert ttm_pbt == 4000
    assert ttm_interest == -200  # 100 + 100 + 100 - 500
    assert ebit == 3800


def test_forward_test_exposes_cash_drag_return_alongside_invested_return(tmp_path: Path) -> None:
    snapshot = tmp_path / "data" / "forward_test" / "snapshots" / "2026-07-21"
    snapshot.mkdir(parents=True)
    pd.DataFrame(
        [
            {"portfolio_id": "EBIT_TEV", "ticker": "AAA", "fill_session_date": "2026-07-21", "close_adjusted": "100", "fill_status": "FILLED", "target_weight": "0.5"},
            {"portfolio_id": "EBIT_TEV", "ticker": "BBB", "fill_session_date": "2026-07-21", "close_adjusted": "50", "fill_status": "FILLED", "target_weight": "0.5"},
        ]
    ).to_csv(snapshot / "fills.csv", index=False, lineterminator="\n")
    pd.DataFrame(
        [{"portfolio_id": "VN_INDEX", "ticker": BENCHMARK_TICKER, "fill_session_date": "2026-07-21", "close_adjusted": "1700", "fill_status": "FILLED", "target_weight": ""}]
    ).to_csv(snapshot / "benchmark.csv", index=False, lineterminator="\n")

    class Client:
        def fetch_price_history(self, ticker: str, months: int = 1) -> pd.DataFrame:
            data = {
                "AAA": [("2026-07-21", 100.0), ("2026-07-22", 110.0)],
                "BBB": [("2026-07-23", 55.0)],
                BENCHMARK_TICKER: [("2026-07-21", 1700.0), ("2026-07-22", 1717.0)],
            }
            return pd.DataFrame(data[ticker], columns=["time", "close"])

    result = build_measurement(
        tmp_path,
        Client(),
        measurement_date=date(2026, 7, 22),
        mode="dry-run",
        run_date=date(2026, 7, 22),
        created_at_utc=datetime(2026, 7, 22, tzinfo=timezone.utc),
        main_sha="a" * 40,
    )
    portfolio = result.portfolio_returns.iloc[0]
    assert portfolio["portfolio_return_pct"] == pytest.approx(10.0)
    assert portfolio["portfolio_return_cash_drag_pct"] == pytest.approx(5.0)


def test_sprint8a3b_uses_raw_close_over_close_adjusted_for_par_floor() -> None:
    capital = pd.DataFrame(
        [
            {
                "ticker": "AAA",
                "year": "2020",
                "fetch_status": "OK",
                "charter_capital_raw": "100000000000",
                "treasury_shares_raw": "-5000000000",
            }
        ]
    )
    # Adjusted close dropped below par (8.0) due to later splits, while raw_close was 20.0 (>= 10.0)
    prices = pd.DataFrame(
        [
            {
                "ticker": "AAA",
                "date": "2020-06-15",
                "raw_close": 20.0,
                "close_adjusted": 8.0,
                "volume": 10000,
            }
        ]
    )
    bounds = build_treasury_bounds(capital, prices)
    assert bounds.iloc[0]["reason"] == "BOUND_OK"
    assert float(bounds.iloc[0]["upper_bound_fraction"]) == pytest.approx(0.05)
