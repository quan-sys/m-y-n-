"""The four changes on a REAL past run of eight saved tickers, plus hand-computed series for the pass rule.

They show the changes do what the spec says and see no later data; they do not say whether a change is good.
"""
import pandas as pd
import pytest

from src.kiem_chung import adjustments as adj
from src.kiem_chung.archive_source import FILES, ROOT, RepoArchive
from src.kiem_chung.replay import BASKET, lists_on, run_on
from src.screen.config import load_screen_config

DAY = "2024-06-28"
TICKERS = ["HPG", "HSG", "DHA", "PVT", "REE", "VCS", "TLG", "PNJ"]
CONFIG = load_screen_config()


@pytest.fixture(scope="module")
def frames():
    out = {name: pd.read_csv(ROOT / path, low_memory=False) for name, path in FILES.items()}
    for name in ("raw", "adjusted", "quarterly", "annual", "events"):
        out[name] = out[name][out[name].ticker.isin(TICKERS)].reset_index(drop=True)
    return out


def _tables(frames):
    archive = RepoArchive(frames)
    result = run_on(archive.at(DAY), DAY, CONFIG)
    values = result.valuations.copy()
    values["high_ratio"] = [adj.high_ratio(archive.adjusted(t), DAY) for t in values.ticker]
    return values, result.gates, result.coverage


@pytest.fixture(scope="module")
def tables(frames):
    return _tables(frames)


def test_without_changes_it_is_the_original_v3_list(frames, tables):
    lists = lists_on(RepoArchive(frames).at(DAY), DAY, CONFIG)
    expected = lists[lists.phien_ban.eq("V3_4_CONG")].ticker.tolist()
    assert expected and adj.shortlist(*tables, CONFIG) == expected


def test_later_data_changes_no_list(frames, tables):
    changed = {k: v.copy() for k, v in frames.items()}
    for name, date, value in (("raw", "date", "raw_close"), ("adjusted", "date", "close_adjusted"),
                              ("quarterly", "available_from", "value"), ("annual", "available_from", "value")):
        later = changed[name][date].gt(DAY)
        assert later.any()
        changed[name].loc[later, value] *= 7
    after = _tables(changed)
    for change in adj.CHANGES:
        assert adj.shortlist(*after, CONFIG, [change]) == adj.shortlist(*tables, CONFIG, [change])


def test_removed_names_leave_the_list_and_inputs_stay_untouched(tables):
    values, gates, coverage = (t.copy() for t in tables)
    base = adj.shortlist(values, gates, coverage, CONFIG)
    gates["fscore_total"] = [4 if t == base[0] else 5 for t in gates.ticker]
    assert adj.shortlist(values, gates, coverage, CONFIG, ["H4"]) == base[1:]
    values["high_ratio"] = [0.1 if t == base[-1] else 0.9 for t in values.ticker]
    assert base[-1] not in adj.shortlist(values, gates, coverage, CONFIG, ["H3"])
    before = gates.copy()
    adj.shortlist(values, gates, coverage, CONFIG, list(adj.CHANGES))
    pd.testing.assert_frame_equal(gates, before)


def test_mscore_cut_flags_only_the_highest_tenth(tables):
    values, gates, coverage = (t.copy() for t in tables)
    base = adj.shortlist(values, gates, coverage, CONFIG)
    gates["m_score"] = [0.0 if t == base[0] else -1.0 - i / 100 for i, t in enumerate(gates.ticker)]
    gates["m_score_flag"] = True  # every name is above -1.78, so the old gate would reject all of them
    chosen = adj.shortlist(values, gates, coverage, CONFIG, ["H1"])
    assert base[0] not in chosen and set(base[1:]) <= set(chosen)


def test_ep_only_ranking_orders_by_ep(tables):
    values, gates, coverage = tables
    chosen = adj.shortlist(values, gates, coverage, CONFIG, ["H2"])
    ep = values.set_index("ticker").norm_e_p[chosen]
    assert len(chosen) > 1 and ep.is_monotonic_decreasing


def test_high_ratio_and_far_third():
    days = pd.bdate_range("2021-01-01", periods=300).strftime("%Y-%m-%d")
    prices = pd.DataFrame({"time": days, "close": [100.0] * 30 + [50.0] * 269 + [40.0]})
    assert adj.high_ratio(prices, days[-1]) == pytest.approx(0.8)  # the 100s are older than 250 sessions
    assert adj.high_ratio(prices, days[260]) == pytest.approx(0.5)
    assert adj.high_ratio(prices, days[150]) is None
    ratios = pd.Series({"A": 0.9, "B": 0.5, "C": 0.8, "D": None, "E": 0.7, "F": 0.6, "G": 0.95})
    assert adj.far_from_high(ratios) == {"B", "F"}


def _rows(day, variant, names, returns):
    return [{"phien_ban": variant, "evaluation_date": day, "ticker": t, "return": r} for t, r in zip(names, returns)]


def test_pass_rule_needs_all_four_cells_and_drops_the_best_name():
    names = [f"T{i}" for i in range(12)]
    old, new = names[:6], names[6:]
    rows = []
    for day in ("2022-03-31", "2024-03-31"):
        rows += _rows(day, adj.BASE, old, [0.0] * 6) + _rows(day, "H1", new, [0.1] * 6)
        # One star in each half: without it H2 is worse than the original.
        rows += _rows(day, "H2", new, [9.0, 9.0, -0.1, -0.1, -0.1, -0.1])
    rows += _rows("2022-03-31", BASKET, names, [0.5] * 12)  # the basket is a yardstick, never judged as a change
    rows += _rows("2022-06-30", adj.BASE, old, [0.0] * 6) + _rows("2022-06-30", "H1", old, [0.0] * 6)
    out = adj.verdict(adj.compare(pd.DataFrame(rows), names)).set_index("thay_doi")
    assert out.ket_luan.to_dict() == {"H1": "ĐẠT", "H2": "KHÔNG ĐẠT"}
    assert out.so_lan_khac["H1"] == 2  # the date with identical lists is not counted
    assert adj.trimmed_mean(pd.Series([0.1, 0.2])) is None
