"""Offline. Event dates and paired quotes from CafeF/KBS December 2026, other paths synthetic."""
from datetime import date

import pandas as pd
import pytest

from scripts.doi_chieu_co_tuc import cafef_price
from src.theo_doi import cham
from src.theo_doi.dividends import EVENTS, UnverifiedDividend, adjustment, compare


def _quotes(ticker, buy, sell, *, adjusted=False):
    e = EVENTS[ticker]
    return pd.DataFrame({"time": ["2026-07-01", e.before, e.ex_date, "2026-12-31"],
                         "close": [buy, e.reference if adjusted else e.raw_before, e.raw_ex, sell]})


@pytest.mark.parametrize("ticker,buy,sell,cfbuy,factor", [
    ("SIP", 50., 41.9, 45.46, 45 / 49.5), ("TV2", 29.1, 24.8, 27.99, 25.3 / 26.3)])
def test_pair_correction_and_no_double_credit(ticker, buy, sell, cfbuy, factor):
    price = _quotes(ticker, buy, sell)
    before = price.copy()
    result = compare(ticker, price, "2026-07-01", "2026-12-31", cfbuy, sell)
    assert result["checked_return"] == pytest.approx(sell / (buy * factor) - 1)
    assert result["kbs_return"] == pytest.approx(sell / buy - 1)
    assert result["data_status"] == "OK" and "vsdc.vn" in result["evidence"]
    pd.testing.assert_frame_equal(price, before)
    corrected = _quotes(ticker, buy * factor, sell, adjusted=True)
    corrected.close *= 0.5  # a later split rescales both endpoints
    second = compare(ticker, corrected, "2026-07-01", "2026-12-31", cfbuy, sell)
    assert second["checked_return"] == pytest.approx(result["checked_return"])
    assert not second["evidence"]


def test_boundaries_and_unknown_discrepancy():
    q = _quotes("SIP", 50., 41.9)
    assert adjustment("SIP", q, "2026-11-19", "2026-12-31") == (1.0, "")
    assert adjustment("SIP", q, "2026-07-01", "2026-11-18") == (1.0, "")
    assert adjustment("SIP", q, "2026-11-18", "2026-11-19")[0] == pytest.approx(45 / 49.5)
    r = compare("ABC", q, "2026-07-01", "2026-12-31", 45.46, 41.9)
    assert r["data_status"] == "REVIEW" and r["checked_return"] is None
    q.loc[1, "close"] = 49.
    for frame in (q, q.drop(1), pd.concat([q, q.iloc[[1]]])):
        with pytest.raises(UnverifiedDividend):
            adjustment("SIP", frame, "2026-07-01", "2026-12-31")


def test_score_run_uses_consistent_adjusted_entry_and_excess_return():
    price = _quotes("SIP", 50., 41.9)
    idx = price.assign(close=100.)
    picks = pd.DataFrame({"ticker": ["SIP", "SIP"], "nhom": ["CHINH", "RO"]})
    rows = cham.score_run({"lan": "test", "as_of": "2026-06-30"}, picks, 6, {"SIP": price}, idx, "2027-01-02")
    assert len(rows) == 2
    for _, row in rows.iterrows():
        assert row.gia_mua == pytest.approx(50 * 45 / 49.5)
        assert row["return"] == pytest.approx(row.gia_ban / row.gia_mua - 1)
        assert row.excess_return == pytest.approx(row["return"])
        assert "vsdc.vn" in row.source


def test_cafef_exact_session_not_previous_quote():
    day = date(2026, 11, 19)
    row = {"Symbol": "SIP", "Ngay": "19/11/2026", "GiaDieuChinh": 43.75, "GiaDongCua": 43.75}
    assert cafef_price({"Data": {"Data": [row]}}, "SIP", day) == 43.75
    for rows in ([], [row, row], [dict(row, Symbol="ABC")], [dict(row, Ngay="18/11/2026")]):
        with pytest.raises(ValueError):
            cafef_price({"Data": {"Data": rows}}, "SIP", day)


def test_missing_ex_date_prevents_scoring_an_unresolved_event():
    price = _quotes("SIP", 50., 41.9)
    idx = price.assign(close=100.)
    picks = pd.DataFrame({"ticker": ["SIP"], "nhom": ["CHINH"]})
    with pytest.raises(UnverifiedDividend):
        cham.score_run({"lan": "test", "as_of": "2026-06-30"}, picks, 6, {"SIP": price.drop(2)}, idx, "2027-01-02")
