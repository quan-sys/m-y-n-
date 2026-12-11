"""Fixture unit tests for diagnostic walk-forward ablation (Sprint 9-6)."""

from __future__ import annotations

import pandas as pd

from scripts.build_walk_forward_ablation import passes_step1_and_fscore, render_report


def test_passes_step1_and_fscore_ignores_franchise_history_bottleneck() -> None:
    passing_row = pd.Series(
        {
            "high_accrual_flag": False,
            "m_score_flag": False,
            "distress_high_risk": False,
            "fscore_status": "SCORED",
            "franchise_status": "INSUFFICIENT_HISTORY",
        }
    )
    failing_row = pd.Series(
        {
            "high_accrual_flag": True,
            "m_score_flag": False,
            "distress_high_risk": False,
            "fscore_status": "SCORED",
            "franchise_status": "OK",
        }
    )
    assert passes_step1_and_fscore(passing_row) is True
    assert passes_step1_and_fscore(failing_row) is False


def test_ablation_report_contains_mandatory_known_biases() -> None:
    df = pd.DataFrame(
        [
            {
                "config_id": "ALL__ebit_tev__VALUE_PLUS_STEP1_AND_FSCORE",
                "start_date": "2020-03-31",
                "end_date": "2025-12-31",
                "n_periods": 23,
                "sample_flag": "OK_FOR_DIAGNOSTIC",
                "cagr": 0.12,
                "annualized_volatility": 0.25,
                "sharpe": 0.48,
                "max_drawdown": -0.35,
            }
        ]
    )
    report = render_report(df)
    assert "## Known biases" in report
    assert "DIAGNOSTIC ONLY" in report
    assert "ALL__ebit_tev__VALUE_PLUS_STEP1_AND_FSCORE" in report
