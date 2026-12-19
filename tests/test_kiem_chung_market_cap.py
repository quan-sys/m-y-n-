"""SYNTHETIC series built by hand; they test the arithmetic of the estimate, not its real-world accuracy
(that is measured by scripts/kiem_chung_hieu_chinh.py against reconstructed raw prices)."""
import pandas as pd
import pytest

from src.kiem_chung.market_cap import annual_dividends_paid, estimate_raw_prices, quarterly_paid_in


def _days(start, end):
    return [d.strftime("%Y-%m-%d") for d in pd.bdate_range(start, end)]


def test_stock_dividend_is_undone_by_share_count():
    days = _days("2021-01-01", "2024-12-31")
    # Raw price 20 until a 100% stock dividend on 2023-01-02, then 10. Adjusted series is 10 throughout.
    adj = pd.Series(10.0, index=days)
    paid_in = pd.Series({"2020-12-31": 1e12, "2022-12-31": 1e12, "2023-03-31": 2e12})
    est = estimate_raw_prices(adj, paid_in, pd.Series(dtype=float))
    assert est["2022-06-01"] == pytest.approx(20.0)
    assert est["2024-06-03"] == pytest.approx(10.0)


def test_cash_dividend_correction_recovers_raw_level():
    days = _days("2020-01-01", "2023-06-30")
    shares = 1e8
    paid_in = pd.Series({"2019-12-31": shares * 10_000})
    raw_price = 50.0  # thousand VND, flat
    dps_yield = 0.05
    dividends = pd.Series({y: dps_yield * raw_price * 1000 * shares for y in (2020, 2021, 2022)})
    # Build the adjusted series exactly as the model assumes (dividends spread evenly through the year).
    adj = {}
    for d in days:
        y = int(d[:4])
        if y == 2023:
            f = 1.0
        else:
            later = (1 - dps_yield) ** (2022 - y)
            frac = (pd.Timestamp(f"{y}-12-31") - pd.Timestamp(d)).days / 365.0
            f = later * (1 - dps_yield * frac)
        adj[d] = raw_price * f
    est = estimate_raw_prices(pd.Series(adj), paid_in, dividends)
    for d in ("2020-03-02", "2021-07-01", "2022-11-01", "2023-05-02"):
        assert est[d] == pytest.approx(raw_price, rel=0.02)
    plain = estimate_raw_prices(pd.Series(adj), paid_in, dividends, cash_correction=False)
    assert plain["2020-03-02"] < raw_price * 0.9  # without the correction 2020 is understated


def test_parsers():
    bs = pd.DataFrame({"item": ["Vốn góp"], "item_en": ["Paid-in capital"], "item_id": ["paid_in_capital"],
                       "2026-Q3": [2e12], "2026-Q2": [1e12]})
    s = quarterly_paid_in(bs)
    assert s.to_dict() == {"2026-06-30": 1e12, "2026-09-30": 2e12}
    cf = pd.DataFrame({"item_id": ["dividends_paid", "dividends_paid", "x"], "item_en": ["Dividends paid"] * 2 + ["Other"],
                       "report_period": ["2024", "2025", "2025"], "value": [-5.0, -7.0, 1.0]})
    div, item = annual_dividends_paid(cf)
    assert item == "dividends_paid" and div.to_dict() == {2024: 5.0, 2025: 7.0}
