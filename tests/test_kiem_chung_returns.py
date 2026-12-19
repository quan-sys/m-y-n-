"""SYNTHETIC price series built by hand; they test the arithmetic, not real-world results."""
import pandas as pd
import pytest

from src.kiem_chung.returns import entry_exit, list_summary, pick_returns


def _series(start, closes):
    dates = pd.bdate_range(start, periods=len(closes))
    return pd.DataFrame({"time": dates.strftime("%Y-%m-%d"), "close": closes})


def test_entry_is_first_session_after_evaluation_date_and_exit_within_horizon():
    idx = _series("2024-03-28", [100.0] * 80)  # 28/3 Thu, 29/3 Fri, 1/4 Mon...
    sessions = pd.Index(idx["time"])
    w = entry_exit(sessions, "2024-03-31", 3, "2030-01-01")
    assert w.entry_date == "2024-04-01"
    assert w.exit_date == "2024-07-01"
    assert entry_exit(sessions, "2024-03-31", 12, "2024-12-31").status == "HORIZON_NOT_REACHED"


def test_returns_excess_and_stopped_trading():
    idx = _series("2024-04-01", [100.0 + i * 0.1 for i in range(300)])
    a = _series("2024-04-01", [10.0 + i * 0.05 for i in range(300)])
    b = _series("2024-04-01", [20.0] * 30)  # stops after 30 sessions
    out = pick_returns({"AAA": a, "BBB": b}, idx, ["AAA", "BBB", "CCC"], "2024-03-31", "2030-01-01")
    three = out[out.horizon_months.eq(3)].set_index("ticker")
    exit_pos = list(idx["time"]).index(three.loc["AAA", "exit_date"])
    assert three.loc["AAA", "return"] == pytest.approx((10.0 + exit_pos * 0.05) / 10.0 - 1)
    assert three.loc["AAA", "excess_return"] == pytest.approx(three.loc["AAA", "return"] - three.loc["AAA", "index_return"])
    assert three.loc["BBB", "status"] == "STOPPED_TRADING_BEFORE_EXIT"
    assert three.loc["BBB", "return"] == pytest.approx(0.0)
    assert three.loc["CCC", "status"] == "MISSING_DATA"
    summary = list_summary(out).set_index("horizon_months")
    assert summary.loc[3, "names"] == 3 and summary.loc[3, "names_with_return"] == 2
