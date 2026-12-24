"""Historical check on small slices of the REAL data saved in this repository plus hand-computed synthetic series.

They show that the replay only uses what was public on the day; they do not prove the saved numbers are right.
"""
import pandas as pd
import pytest

from src.kiem_chung import tables, timing
from src.kiem_chung.archive_source import FILES, ROOT, RepoArchive, add_other_income, shares_on
from src.kiem_chung.replay import BASKET, lists_on
from src.screen import pipeline
from src.screen.config import load_screen_config
from src.screen.sources import ReplaySource
from src.screen.valuation import ManualInputs

DAY = "2024-06-28"
TICKERS = ["HPG", "HSG", "DHA", "PVT", "REE", "VCS", "TLG", "PNJ"]
CONFIG = load_screen_config()


@pytest.fixture(scope="module")
def frames():
    out = {name: pd.read_csv(ROOT / path, low_memory=False) for name, path in FILES.items()}
    for name in ("raw", "adjusted", "quarterly", "annual", "events"):
        out[name] = out[name][out[name].ticker.isin(TICKERS)].reset_index(drop=True)
    return out


@pytest.fixture(scope="module")
def chosen(frames):
    return lists_on(RepoArchive(frames).at(DAY), DAY, CONFIG)


def test_changing_everything_after_the_day_does_not_change_the_lists(frames, chosen):
    changed = {k: v.copy() for k, v in frames.items()}
    for name, column in (("raw", "raw_close"), ("adjusted", "close_adjusted")):
        later = changed[name].date.gt(DAY)
        assert later.any()
        changed[name].loc[later, column] *= 7
    for name in ("quarterly", "annual"):
        later = changed[name].available_from.gt(DAY)
        assert later.any()
        changed[name].loc[later, "value"] *= -3
    later = changed["events"].exright_date.astype(str).str[:10].gt(DAY)
    assert later.any()
    changed["events"].loc[later, "exercise_ratio"] = 9.0
    archive = RepoArchive(changed)
    pd.testing.assert_frame_equal(lists_on(archive.at(DAY), DAY, CONFIG), chosen)
    # Same for the signals; the trough measure is the one thing that must react to later data.
    before = RepoArchive(frames)
    for t in TICKERS:
        assert timing.signal_turning(archive.earnings(t), DAY) == timing.signal_turning(before.earnings(t), DAY)
        assert timing.signal_price_stopped_falling(archive.adjusted(t), DAY) == timing.signal_price_stopped_falling(before.adjusted(t), DAY)
    assert any(timing.earnings_trough(archive.earnings(t), DAY) != timing.earnings_trough(before.earnings(t), DAY) for t in TICKERS)


def test_full_gate_list_is_exactly_what_the_screener_itself_returns(frames, chosen):
    config = {**CONFIG, "INDUSTRY_TABLE_SCOPE": "LIQUID", "NORM_FINANCIAL_INCOME": "GIU_NGUYEN"}
    own = pipeline.run(RepoArchive(frames).at(DAY), as_of=DAY, config=config, manual=ManualInputs(), log=lambda *_: None)
    assert own.summary["shortlist_tickers"]
    assert chosen[chosen.phien_ban.eq("V3_6_CONG")].ticker.tolist() == own.summary["shortlist_tickers"]
    assert set(chosen[chosen.phien_ban.eq("V3_4_CONG")].ticker) <= set(chosen[chosen.phien_ban.eq(BASKET)].ticker)


def test_other_income_identity_on_saved_real_income_statements():
    checked = 0
    for path in sorted((ROOT / "archive/runs/2026-10-29/raw").glob("*/income_statement.csv")):
        raw = pd.read_csv(path).drop_duplicates("item_id").set_index("item_id")
        for column in [c for c in raw if c.startswith("20")]:
            gap = raw.loc["net_accounting_profit_loss_before_tax", column] - raw.loc["operating_profit_loss", column] - raw.loc["net_other_income_expenses", column]
            assert abs(gap) <= 1e6
            checked += 1
    assert checked > 400


def test_other_income_is_not_invented_when_an_input_is_missing():
    rows = pd.DataFrame({"ticker": ["A", "A", "B"], "fiscal_year": [2020, 2020, 2020], "value": [100.0, 80.0, 50.0],
                         "item_id": ["net_accounting_profit_loss_before_tax", "operating_profit_loss", "net_accounting_profit_loss_before_tax"]})
    derived = add_other_income(rows).query("item_id == 'net_other_income_expenses'")
    assert derived[["ticker", "value"]].values.tolist() == [["A", 20.0]]


def test_share_count_uses_published_report_and_rolls_forward_past_splits_only():
    paid_in = pd.DataFrame({"fiscal_year": [2021, 2022], "period_end": ["2021-12-31", "2022-12-31"],
                            "available_from": ["2022-03-31", "2023-03-31"], "value": [1e12, 9e12]})
    events = pd.DataFrame({"exright_date": ["2021-06-01", "2022-05-10", "2022-09-01"], "exercise_ratio": [1.0, 0.5, 1.0]})
    assert shares_on(paid_in, events, "2022-06-30") == pytest.approx(150e6)  # 100m x 1.5; 2021 split already in the report
    with pytest.raises(ValueError):
        shares_on(paid_in, events, "2022-03-30")


def _earnings(values, first=2020):
    quarters = [f"{first + i // 4}Q{i % 4 + 1}" for i in range(len(values))]
    ends = [pd.Period(q, freq="Q").end_time for q in quarters]
    return pd.DataFrame({"quarter": quarters, "available_from": [(e + pd.Timedelta(days=30)).strftime("%Y-%m-%d") for e in ends], "value": values})


def test_earnings_trough_counts_quarters_after_the_pick():
    # Trailing sums from 2020Q4: 40, 35, 30, 25, 35 -> lowest three quarters after 2020Q4.
    falling = _earnings([10, 10, 10, 10, 5, 5, 5, 20])
    assert timing.earnings_trough(falling, "2021-03-31") == 3
    assert timing.earnings_trough(_earnings([10] * 4 + [11, 12, 13, 14]), "2021-03-31") == 0
    assert timing.earnings_trough(falling.iloc[:7], "2021-03-31") is None  # later quarters missing: not guessed
    assert [timing.trough_group(q) for q in (0, 2, 3, None)] == ["sau đáy", "trước đáy 1-2 quý", "trước đáy từ 3 quý", "MISSING_DATA"]


def test_signals_on_hand_built_series():
    up = _earnings([10, 10, 10, 10, 9, 9, 11, 12])
    assert timing.signal_turning(up, "2022-03-31") is True
    assert timing.signal_turning(up, "2021-11-15") is False  # only one improving quarter was public
    days = pd.bdate_range("2021-01-01", periods=120).strftime("%Y-%m-%d")
    rising = pd.DataFrame({"time": days, "close": [10 + i * 0.1 for i in range(120)]})
    falling = rising.assign(close=[30 - i * 0.1 for i in range(120)])
    assert timing.signal_price_stopped_falling(rising, days[-1]) is True
    assert timing.signal_price_stopped_falling(falling, days[-1]) is False


def test_price_trough():
    days = pd.date_range("2021-01-01", "2023-06-30", freq="D").strftime("%Y-%m-%d")
    prices = pd.DataFrame({"time": days, "close": [10.0] * len(days)})
    prices.loc[prices.time.eq("2022-03-02"), "close"] = 5.0
    prices.loc[prices.time.eq("2022-12-01"), "close"] = 8.0
    out = timing.price_trough(prices, "2022-06-01")
    assert out["thang_tu_day_gia"] == pytest.approx(3.0, abs=0.1)
    assert out["giam_them_12t"] == pytest.approx(-0.2)


def test_list_returns_are_equal_weight_against_index_and_basket():
    rows = pd.DataFrame({"phien_ban": ["V3_4_CONG", "V3_4_CONG", BASKET, BASKET], "evaluation_date": "2024-03-31", "horizon_months": 12,
                         "ticker": ["A", "B", "A", "C"], "return": [0.3, 0.1, 0.3, 0.5], "index_return": 0.05})
    row = tables.list_returns(rows).query("phien_ban == 'V3_4_CONG'").iloc[0]
    assert row.hon_vnindex == pytest.approx(0.15) and row.hon_ro == pytest.approx(-0.2) and row.giai_doan == "kiểm (từ 2024)"


class _PaidInShares(ReplaySource):
    """The saved 29/10 run, but with the share count estimated from paid-in capital as the historical check does."""

    def company_shares(self, ticker):
        frame = self.quarterly(ticker, "balance_sheet")
        row = frame[frame.item_id.eq("paid_in_capital")].iloc[0]
        return float(row[max(c for c in frame.columns if c.startswith("20"))]) / 10_000, "paid_in"


def test_saved_october_run_is_reproduced_with_estimated_shares():
    folder = ROOT / "archive/runs/2026-10-29"
    saved = set(pd.read_csv(folder / "shortlist.csv").ticker)
    run = pipeline.run(_PaidInShares(folder, "2026-10-29"), as_of="2026-10-29", config=CONFIG,
                       manual=pipeline.load_manual_inputs(folder / "manual_inputs"), log=lambda *_: None)
    now = set(run.summary["shortlist_tickers"])
    assert len(saved) == 28 and now == saved
