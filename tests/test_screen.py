"""Tests for the lean screener (docs/SPEC_SCREENER_V2_LEAN.md).

These tests use saved real responses from the 2026-10-29 run (archive/runs/2026-10-29/raw) or small
hand-built frames. They never call a real API. Passing fixture tests show the code behaves as intended
on these inputs; they do not prove the real-world financial numbers are correct.
"""
from __future__ import annotations

import json
import sys
import types
from pathlib import Path

import pandas as pd
import pytest

from src.screen.config import load_screen_config
from src.screen.flags import compute_flags
from src.screen.freshness import expected_latest_fiscal_year, expected_latest_quarter, needs_refetch
from src.screen.liquidity import median_liquidity, price_change_12m
from src.screen.report import summary_table, unique_run_dir, write_run
from src.screen.sources import LiveSource, ReplaySource

ROOT = Path(__file__).resolve().parents[1]
RUN_2026_10_29 = ROOT / "archive" / "runs" / "2026-10-29"
CONFIG = load_screen_config()


def _history(values: list[tuple[float, float]], end: str = "2026-10-29") -> pd.DataFrame:
    dates = pd.bdate_range(end=end, periods=len(values))
    return pd.DataFrame({"time": dates.strftime("%Y-%m-%d 07:00:00"), "close": [v[0] for v in values], "volume": [v[1] for v in values]})


# ---------- liquidity ----------

def test_median_liquidity_ignores_one_quiet_session():
    # 19 normal sessions at 20.0 (thousand VND) x 300,000 shares = 6 bn VND, last session only 1,000 shares.
    history = _history([(20.0, 300_000)] * 19 + [(20.0, 1_000)])
    result = median_liquidity(history, "2026-10-29", CONFIG)
    assert result.passed
    assert result.median_value_vnd == pytest.approx(6_000_000_000)


def test_median_liquidity_rejects_low_median_even_with_one_spike():
    history = _history([(20.0, 10_000)] * 19 + [(20.0, 50_000_000)])
    result = median_liquidity(history, "2026-10-29", CONFIG)
    assert not result.passed
    assert result.reject_reason == "LOW_MEDIAN_VALUE_20D"
    assert result.mean_value_vnd > CONFIG["LIQ_MIN_MEDIAN_VALUE_VND"]  # the old mean rule would have passed it


def test_median_liquidity_rejects_too_few_active_sessions_and_stale_quotes():
    sparse = _history([(20.0, 900_000)] * 10 + [(20.0, 0)] * 10)
    assert median_liquidity(sparse, "2026-10-29", CONFIG).reject_reason == "TOO_FEW_ACTIVE_SESSIONS_20D"
    stale = _history([(20.0, 900_000)] * 20, end="2026-10-01")
    assert median_liquidity(stale, "2026-10-29", CONFIG).reject_reason == "STALE_QUOTE"


def test_median_liquidity_on_saved_real_pnj_history():
    history = pd.read_csv(RUN_2026_10_29 / "raw" / "PNJ" / "ohlcv.csv")
    result = median_liquidity(history, "2026-10-29", CONFIG)
    assert result.passed and result.latest_session == "2026-10-29"
    # Saved real response: 63.03 on 2025-10-29 and 16.05 on 2026-10-29 (thousand VND).
    assert price_change_12m(history, "2026-10-29") == pytest.approx(16.05 / 63.03 - 1)


def test_price_history_unit_is_multiplied_by_1000_once(tmp_path):
    source = LiveSource(cache_dir=tmp_path, as_of="2026-10-29", config=CONFIG)
    history = pd.read_csv(RUN_2026_10_29 / "raw" / "PNJ" / "ohlcv.csv")
    assert source.last_price_vnd("PNJ", history) == pytest.approx(16050)


# ---------- freshness / cache ----------

def test_expected_periods_follow_statutory_lags():
    assert expected_latest_quarter("2026-10-29") == "2026Q2"  # Q3 deadline is 30/10
    assert expected_latest_quarter("2026-10-30") == "2026Q3"
    assert expected_latest_quarter("2026-01-15") == "2025Q3"
    assert expected_latest_fiscal_year("2026-03-30") == "2024"
    assert expected_latest_fiscal_year("2026-03-31") == "2025"


@pytest.mark.parametrize(
    ("cached", "fetched_on", "expected", "as_of", "refetch", "reason"),
    [
        (None, None, "2026Q3", "2026-11-10", True, "NO_CACHE"),
        ("2026Q3", "2026-11-01", "2026Q3", "2026-11-10", False, "CACHE_CURRENT"),
        ("2026Q2", "2026-11-01", "2026Q3", "2026-11-10", True, "EXPECTED_NEWER_PERIOD"),
        ("2026Q2", "2026-11-10", "2026Q3", "2026-11-10", False, "FETCHED_TODAY_NEWER_PERIOD_NOT_YET_PUBLISHED"),
        ("2026Q3", "2026-09-01", "2026Q3", "2026-11-10", True, "CACHE_OLDER_THAN_MAX_AGE"),
    ],
)
def test_needs_refetch(cached, fetched_on, expected, as_of, refetch, reason):
    assert needs_refetch(
        cached_latest_period=cached, cached_fetched_on=fetched_on, expected_period=expected, as_of=as_of, max_age_days=30
    ) == (refetch, reason)


def _fake_vnstock(calls: list[str]) -> types.ModuleType:
    """Fake vnstock that returns SAVED REAL responses from the 2026-10-29 run and counts calls."""
    raw = RUN_2026_10_29 / "raw"

    class Finance:
        def __init__(self, source, symbol, period):
            self.symbol = symbol

        def income_statement(self, **kwargs):
            calls.append(f"{self.symbol}:income_statement")
            return pd.read_csv(raw / self.symbol / "income_statement.csv")

        def balance_sheet(self, **kwargs):
            calls.append(f"{self.symbol}:balance_sheet")
            return pd.read_csv(raw / self.symbol / "balance_sheet.csv")

    class Quote:
        def __init__(self, source, symbol):
            self.symbol = symbol

        def history(self, start, end):
            calls.append(f"{self.symbol}:ohlcv")
            return pd.read_csv(raw / self.symbol / "ohlcv.csv")

    class Company:
        def __init__(self, source, symbol):
            self.symbol = symbol

        def overview(self):
            calls.append(f"{self.symbol}:company")
            return pd.read_csv(raw / self.symbol / "company.csv")

    module = types.ModuleType("vnstock")
    module.Finance, module.Quote, module.Company = Finance, Quote, Company
    return module


def test_live_source_uses_cache_until_a_new_quarter_is_due(tmp_path, monkeypatch):
    calls: list[str] = []
    monkeypatch.setitem(sys.modules, "vnstock", _fake_vnstock(calls))
    config = {**CONFIG, "FETCH_PACING_SECONDS": 0}
    first = LiveSource(cache_dir=tmp_path, as_of="2026-11-05", config=config)
    first.quarterly("VTO", "income_statement")
    shares, _ = first.company_shares("VTO")
    assert shares > 0
    assert calls == ["VTO:income_statement", "VTO:company"]
    # The saved VTO response already holds 2026Q3, the expected quarter in November: no new call.
    later = LiveSource(cache_dir=tmp_path, as_of="2026-11-10", config=config)
    later.quarterly("VTO", "income_statement")
    later.company_shares("VTO")
    assert calls == ["VTO:income_statement", "VTO:company"]
    # 2026Q4 becomes due on 2027-01-30, so the statement is fetched again.
    due = LiveSource(cache_dir=tmp_path, as_of="2027-01-30", config=config)
    due.quarterly("VTO", "income_statement")
    assert calls[-1] == "VTO:income_statement" and len(calls) == 3


def test_live_source_refetches_a_provider_that_still_lags_a_quarter(tmp_path, monkeypatch):
    calls: list[str] = []
    monkeypatch.setitem(sys.modules, "vnstock", _fake_vnstock(calls))
    config = {**CONFIG, "FETCH_PACING_SECONDS": 0}
    # The saved PVT response stops at 2026Q2 although 2026Q3 is due in November: ask again next day.
    LiveSource(cache_dir=tmp_path, as_of="2026-11-05", config=config).quarterly("PVT", "income_statement")
    LiveSource(cache_dir=tmp_path, as_of="2026-11-05", config=config).quarterly("PVT", "income_statement")
    LiveSource(cache_dir=tmp_path, as_of="2026-11-06", config=config).quarterly("PVT", "income_statement")
    assert calls == ["PVT:income_statement", "PVT:income_statement"]


# ---------- red flags ----------

def _clean_row(**overrides):
    row = {
        "e_p": 0.10,
        "latest_quarter_earnings_parent": 100.0,
        "price_change_12m": -0.10,
        "shares_outstanding": 100_000_000,
        "paid_in_capital_vnd": 1_000_000_000_000,
        "ttm_earnings_parent": 400.0,
        "prior_ttm_earnings_parent": 350.0,
        "ttm_financial_income": 10.0,
        "ttm_net_other_income": 5.0,
        "ttm_pbt": 500.0,
        "annual_cfo": 450.0,
        "annual_npat": 400.0,
        "quarter": "2026Q3",
        "expected_quarter": "2026Q3",
        "price_vnd": 25_000,
        "m_score_status": "SCORED",
        "franchise_status": "SCORED",
        "fscore_status": "SCORED",
    }
    row.update(overrides)
    return row


def test_clean_row_raises_no_flag():
    assert compute_flags(_clean_row(), CONFIG) == ([], [])


@pytest.mark.parametrize(
    ("overrides", "flag"),
    [
        ({"e_p": 0.30}, "PE_RAT_THAP"),
        ({"latest_quarter_earnings_parent": -1.0}, "QUY_GAN_NHAT_LO"),
        ({"price_change_12m": -0.60}, "GIA_GIAM_MANH_12T"),
        ({"shares_outstanding": 150_000_000}, "SO_CP_LECH_VON_DIEU_LE"),
        ({"ttm_earnings_parent": 800.0, "prior_ttm_earnings_parent": 300.0}, "LOI_NHUAN_DOT_BIEN"),
        ({"ttm_financial_income": 200.0, "ttm_net_other_income": 100.0}, "LAI_NGOAI_CORE_CAO"),
        ({"annual_cfo": 100.0}, "DONG_TIEN_YEU"),
        ({"quarter": "2026Q2"}, "QUY_CU"),
        ({"price_vnd": 16.05}, "GIA_LECH_DON_VI"),
        ({"franchise_status": "UNSCORED_INSUFFICIENT_HISTORY"}, "THIEU_LICH_SU"),
    ],
)
def test_each_flag(overrides, flag):
    raised, _ = compute_flags(_clean_row(**overrides), CONFIG)
    assert raised == [flag]


def test_missing_inputs_are_reported_unchecked_not_clean():
    raised, unchecked = compute_flags(_clean_row(annual_cfo=None, e_p=""), CONFIG)
    assert raised == []
    assert unchecked == ["PE_RAT_THAP", "DONG_TIEN_YEU"]


# ---------- end-to-end offline replay of the 2026-10-29 run ----------

@pytest.fixture(scope="module")
def replay_2026_10_29():
    from src.screen.pipeline import load_manual_inputs, run

    source = ReplaySource(RUN_2026_10_29, "2026-10-29")
    return run(source, as_of="2026-10-29", config=CONFIG, manual=load_manual_inputs(RUN_2026_10_29 / "manual_inputs"), log=lambda *_: None)


def test_replay_reproduces_the_28_name_shortlist_exactly(replay_2026_10_29):
    saved = pd.read_csv(RUN_2026_10_29 / "shortlist.csv")
    new = replay_2026_10_29.shortlist
    assert new.ticker.tolist() == saved.ticker.tolist()
    merged = saved.merge(new, on="ticker", suffixes=("_saved", "_new"))
    for column in ("e_p", "ebit_tev", "tev", "market_cap_vnd", "ttm_earnings_parent", "best_value_rank", "fscore_total"):
        saved_values = pd.to_numeric(merged[f"{column}_saved"])
        new_values = pd.to_numeric(merged[f"{column}_new"])
        # Identical up to CSV float round-trip (about 1e-16 on a ratio); VND amounts match exactly.
        assert ((saved_values - new_values).abs() <= 1e-12 * saved_values.abs().clip(lower=1)).all(), column


def test_replay_flags_pnj_as_cheap_for_a_reason(replay_2026_10_29):
    pnj = replay_2026_10_29.shortlist.set_index("ticker").loc["PNJ"]
    for flag in ("PE_RAT_THAP", "QUY_GAN_NHAT_LO", "GIA_GIAM_MANH_12T"):
        assert flag in pnj["flags"].split("|")
    assert "SO_CP_LECH_VON_DIEU_LE" not in pnj["flags"].split("|")  # 5,119 bn paid-in / 10,000 VND matches the share count


def test_replay_coverage_has_one_reason_per_ticker(replay_2026_10_29):
    coverage = replay_2026_10_29.coverage
    assert coverage.ticker.is_unique
    assert len(coverage) == 1518
    assert coverage.reject_reason.ne("").all()
    assert coverage.reject_reason.eq("SELECTED").sum() == 28
    assert coverage.loc[coverage.ticker.eq("IDC"), "reject_reason"].item() == "EXCLUDED_BY_USER"


# ---------- outputs ----------

def test_write_run_never_overwrites_and_marks_new_vs_kept(tmp_path, replay_2026_10_29):
    first = write_run(replay_2026_10_29, tmp_path)
    second = write_run(replay_2026_10_29, tmp_path)
    assert first.name == "2026-10-29" and second.name == "2026-10-29_2"
    summary = pd.read_csv(second / "tom_tat.csv", encoding="utf-8-sig")
    assert summary["so_voi_lan_truoc"].eq("GIỮ").all()
    assert len(summary.columns) == 13
    assert pd.read_csv(second / "rot_ra.csv", encoding="utf-8-sig").empty
    meta = json.loads((second / "run_summary.json").read_text(encoding="utf-8"))
    assert meta["previous_run"] == "2026-10-29"


def test_unique_run_dir(tmp_path):
    (tmp_path / "2026-12-01").mkdir()
    assert unique_run_dir(tmp_path, "2026-12-01").name == "2026-12-01_2"


def test_summary_table_first_run_label():
    frame = pd.DataFrame(
        [{"ticker": "AAA", "exchange": "HOSE", "icb2": "x", "price_vnd": 1, "e_p": 0.2, "ebit_tev": 0.1, "selected_by": "e_p|ebit_tev",
          "quarter": "2026Q3", "fscore_total": 5, "median_value_20d_vnd": 4e9, "annual_cfo": 1, "annual_npat": 2, "flags": "PE_RAT_THAP"}]
    )
    table = summary_table(frame, set())
    assert table.loc[0, "pe"] == 5.0 and table.loc[0, "lot_theo"] == "E/P + EBIT/TEV"
    assert table.loc[0, "so_voi_lan_truoc"] == "LẦN ĐẦU"
