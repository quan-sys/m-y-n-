"""Tests for docs/SPEC_CHAM_DIEM_THAT.md.

All companies and prices are SYNTHETIC, built by hand. They check the rules on these inputs; they do not prove real-world
financial correctness. No test calls a real API.
"""
from __future__ import annotations

import json

import pandas as pd
import pytest

from scripts import cham_diem, screen
from src.kiem_chung import adjustments as adj
from src.screen import normalized as norm
from src.screen import pipeline
from src.screen.config import load_screen_config
from src.screen.direct_client import DirectClient, SourceHTTPError
from src.theo_doi import cham, so

CONFIG = {**load_screen_config(), "RANK_MAX_PER_INDUSTRY": 0, "FETCH_PACING_SECONDS": 0.0}
TICKERS = [f"T{i:02d}" for i in range(10)]


def _result(as_of="2027-02-15", quarter="2026Q4", m_scores=None, price_errors=0, reasons=None) -> pipeline.RunResult:
    """Ten names, T00 cheapest. By default T00 breaks the fixed -1.78 cut and so does T09, whose score is highest."""
    m_scores = m_scores or [-1.5, *[-3.0 + i * 0.1 for i in range(8)], -1.0]
    values = pd.DataFrame([{
        "ticker": t, "data_status": "OK", "reject_reason": (reasons or {}).get(t, ""), "norm_status": "DU_LICH_SU", "norm_e_p": 0.30 - i * 0.01,
        "norm_ebit_tev": 0.30 - i * 0.01, "norm_pe": 1 / (0.30 - i * 0.01), "norm_earnings_avg": 1.0, "norm_ebit_avg": 1.0,
        "icb3_name": "Thử", "icb2": "Thử", "eligibility_pass": True, "median_value_20d_vnd": 5e9, "price_vnd": 10000.0,
        "quarter": quarter, "source": "SYNTHETIC", "as_of": as_of} for i, t in enumerate(TICKERS)])
    gates = pd.DataFrame([{
        "ticker": t, "sta_status": "SCORED", "high_accrual_flag": False, "snoa_status": "SCORED", "m_score_status": "SCORED",
        "m_score": m, "m_score_flag": m > -1.78, "distress_status": "SCORED", "distress_high_risk": False, "fscore_status": "SCORED",
        "franchise_status": "SCORED"} for t, m in zip(TICKERS, m_scores)])
    coverage = pd.DataFrame({"ticker": TICKERS, "reject_reason": "", "data_status": ["API_ERROR"] * price_errors + ["OK"] * (10 - price_errors)})
    passing = {r["ticker"] for r in gates.to_dict("records") if not norm.failed_gates(r)}
    shortlist, near, ranks = pipeline._rank_v3(values, gates, passing, coverage.copy(), CONFIG)
    return pipeline.RunResult(as_of=as_of, coverage=coverage, gates=gates, valuations=values, ranks=ranks, shortlist=shortlist,
                              restatements=pd.DataFrame(), fetch_log=pd.DataFrame(), near_miss=near,
                              summary={"in_scope": 10, "expected_latest_quarter": quarter, "rank_mode": "NORMALIZED_V3"})


def _names(folder, name):
    table = pd.read_csv(folder / "danh_sach.csv", encoding="utf-8-sig")
    return table[table.nhom.eq(name)].ticker.tolist()


# ---------- the ledger ----------

def test_h1_replaces_only_the_mscore_cut_and_leaves_the_main_list_alone(tmp_path):
    result = _result()
    before = (result.shortlist.copy(), result.gates.copy(), result.valuations.copy(), result.coverage.copy())
    folder, _ = so.record(result, CONFIG, tmp_path)
    for old, new in zip(before, (result.shortlist, result.gates, result.valuations, result.coverage)):
        pd.testing.assert_frame_equal(old, new)
    # Fixed cut -1.78 rejects T00 (-1.5) and T09 (-1.0). Ten scores: T09 ranks 10/10 and T00 9/10, both >= 90%.
    assert _names(folder, so.MAIN) == TICKERS[1:9]
    assert _names(folder, so.H1) == TICKERS[1:9]
    assert _names(folder, so.BASKET) == TICKERS


def test_h1_by_hand_when_scores_are_all_below_or_all_above_the_fixed_cut(tmp_path):
    high = _result(m_scores=[-1.0 - i * 0.05 for i in range(10)])  # every name breaks -1.78
    assert high.shortlist.empty
    assert so.h1_shortlist(high, CONFIG).ticker.tolist() == TICKERS[2:]  # the two highest scores (90% and 100%) fail
    unscored = _result()
    unscored.gates.loc[5, ["m_score", "m_score_status"]] = [None, "UNSCORED"]
    assert "T05" not in so.h1_shortlist(unscored, CONFIG).ticker.tolist()


def test_h1_flag_is_the_formula_used_in_the_historical_check():
    assert CONFIG["TRACK_H1_WORST_MSCORE_PCT"] == adj.WORST_MSCORE_PCT
    result = _result()
    past = adj.shortlist(result.valuations.assign(high_ratio=1.0), result.gates, result.coverage, CONFIG, ["H1"])
    assert so.h1_shortlist(result, CONFIG).ticker.tolist() == past


@pytest.mark.parametrize("as_of,replay,mode,recorded", [
    ("2027-02-15", False, "NORMALIZED_V3", True),
    ("2027-02-14", False, "NORMALIZED_V3", False),
    ("2027-02-15", True, "NORMALIZED_V3", False),
    ("2027-02-15", False, "TTM_V2", False),
])
def test_only_a_real_run_of_today_is_recorded(as_of, replay, mode, recorded):
    assert (so.skip_reason(as_of, "2027-02-15", replay, {**CONFIG, "RANK_MODE": mode}) == "") is recorded


def test_only_the_first_complete_run_of_a_quarter_is_official(tmp_path):
    def official(**kwargs):
        return so.record(_result(**kwargs), CONFIG, tmp_path)[1]["chinh_thuc"]

    assert not official(as_of="2027-01-29", quarter="2026Q4")  # before TRACK_START
    assert not official(as_of="2027-02-10", price_errors=1)  # 10% of downloads failed
    assert official(as_of="2027-02-15")
    assert not official(as_of="2027-02-20")
    assert official(as_of="2027-05-10", quarter="2027Q1")


def test_failed_statement_downloads_make_a_run_incomplete(tmp_path):
    _, info = so.record(_result(reasons={"T03": "SourceHTTPError: HTTP 500 from x"}), CONFIG, tmp_path)
    assert info["data_status"] == so.NOT_ENOUGH and info["ty_le_loi_tai"] == pytest.approx(0.1)
    _, info = so.record(_result(reasons={"T03": "TEV_COMPONENTS_MISSING:x"}), CONFIG, tmp_path)
    assert info["data_status"] == so.OK


def test_a_second_run_never_overwrites_and_an_edited_list_stops_everything(tmp_path):
    first, _ = so.record(_result(), CONFIG, tmp_path)
    original = (first / "danh_sach.csv").read_bytes()
    second, _ = so.record(_result(), CONFIG, tmp_path)
    assert second.name == "2027-02-15_2" and (first / "danh_sach.csv").read_bytes() == original
    (first / "danh_sach.csv").write_bytes(original.replace(b"T01", b"ZZZ"))
    with pytest.raises(so.LedgerChanged):
        so.load_entries(tmp_path)
    assert cham_diem.main(["--so-dir", str(tmp_path)], client=FakeClient({}), today="2027-06-01") == 2


def test_a_correction_replaces_the_run_it_names(tmp_path):
    so.record(_result(), CONFIG, tmp_path)
    second, info = so.record(_result(), CONFIG, tmp_path)
    (second / "thong_tin.json").write_text(json.dumps({**info, "dinh_chinh_cho": "2027-02-15"}, default=str), encoding="utf-8")
    assert [e["lan"] for e in so.load_entries(tmp_path)] == ["2027-02-15_2"]


def test_screen_reports_a_ledger_failure_instead_of_hiding_it(tmp_path, monkeypatch, capsys):
    class Args:
        as_of, replay, so_dir = "2027-02-15", None, tmp_path

    def broken(*_):
        raise OSError("disk full")

    monkeypatch.setattr(so, "record", broken)
    assert screen._record(_result(), CONFIG, Args, "2027-02-15") == 3
    assert "OSError: disk full" in capsys.readouterr().out
    assert screen._record(_result(), CONFIG, Args, "2027-02-16") == 0  # not today's run: nothing is written
    assert not list(tmp_path.iterdir())


# ---------- scoring ----------

SESSIONS = pd.bdate_range("2027-01-04", "2028-12-29").strftime("%Y-%m-%d")


def _series(rate=0.0, start=10.0, until=None):
    days = [d for d in SESSIONS if until is None or d <= until]
    return pd.DataFrame({"time": days, "close": [start * (1 + rate) ** i for i in range(len(days))]})


class FakeClient:
    def __init__(self, series, failing=None):
        self.series, self.failing, self.calls = series, failing or {}, []

    def closes(self, symbol, start, end, index=False):
        self.calls.append(symbol)
        if symbol in self.failing:
            raise self.failing[symbol]
        frame = _series(start=1000.0) if index else self.series.get(symbol, _series().iloc[0:0])
        return frame[frame.time.between(start, end)].reset_index(drop=True)


@pytest.fixture
def no_pause(monkeypatch):
    monkeypatch.setattr(cham_diem.time, "sleep", lambda _: None)


def _run(root, client, today, *extra):
    return cham_diem.main(["--so-dir", str(root), *extra], client=client, today=today)


def _totals(root):
    return pd.concat([pd.read_csv(p, encoding="utf-8-sig") for p in sorted((root / "ket_qua").glob("*/tong_hop.csv"))])


def _flat(**changed):
    return {**{t: _series() for t in TICKERS}, **changed}


def test_nothing_is_scored_before_its_exit_date_and_nothing_twice(tmp_path, no_pause, capsys):
    so.record(_result(), CONFIG, tmp_path)  # run Monday 15/2, bought at the close of Tuesday 16/2, 3 months = 16/5 (a Sunday)
    assert _run(tmp_path, FakeClient(_flat()), "2027-05-16") == 0
    assert not (tmp_path / "ket_qua").exists()
    assert _run(tmp_path, FakeClient(_flat()), "2027-05-17") == 0
    totals = _totals(tmp_path)
    assert set(totals.horizon_months) == {3} and set(totals.entry_date) == {"2027-02-16"} and set(totals.exit_date) == {"2027-05-14"}
    client = FakeClient(_flat())
    assert _run(tmp_path, client, "2027-05-18") == 0
    assert client.calls == ["VNINDEX"] and "chưa có kỳ nào" in capsys.readouterr().out
    assert _run(tmp_path, FakeClient(_flat()), "2028-03-01") == 0  # late scoring fills the other two horizons
    assert set(_totals(tmp_path).horizon_months) == {3, 6, 12}


def test_returns_against_basket_by_hand(tmp_path, no_pause):
    """T01 doubles between entry and exit, everything else is flat; the main list has 8 names, the basket 10."""
    so.record(_result(), CONFIG, tmp_path)
    jump = _series()
    jump.loc[jump.time.gt("2027-03-01"), "close"] = 20.0
    assert _run(tmp_path, FakeClient(_flat(T01=jump)), "2027-05-17") == 0
    rows = _totals(tmp_path).set_index("nhom")
    assert rows.loc["CHINH", "loi_nhuan"] == pytest.approx(1 / 8)
    assert rows.loc["RO", "loi_nhuan"] == pytest.approx(1 / 10)
    assert rows.loc["CHINH", "hon_ro"] == pytest.approx(1 / 8 - 1 / 10)
    assert rows.loc["CHINH", "hon_vnindex"] == pytest.approx(1 / 8)
    assert rows.loc["CHINH", "loi_nhuan_bo_ma_tot_nhat"] == pytest.approx(0.0)
    assert rows.loc[cham.DIFF, "loi_nhuan"] == pytest.approx(0.0) and rows.loc[cham.DIFF, "so_ma"] == 0
    detail = pd.read_csv(next(tmp_path.glob("ket_qua/*/tung_ma.csv")), encoding="utf-8-sig").query("ticker == 'T01' and nhom == 'CHINH'")
    assert detail[["gia_mua", "gia_ban"]].iloc[0].tolist() == [10.0, 20.0]


def test_a_dividend_does_not_look_like_a_loss(tmp_path, no_pause):
    """The provider halves every earlier close after a 2-for-1 event. Both closes come from that same new download, so
    the return stays 0%, although the price saved in the ledger (10,000) is now twice the refetched one."""
    so.record(_result(), CONFIG, tmp_path)
    _run(tmp_path, FakeClient(_flat(**{t: _series(start=5.0) for t in TICKERS})), "2027-05-17")
    assert _totals(tmp_path).loi_nhuan.abs().max() == pytest.approx(0.0)


def test_missing_and_stopped_names_are_counted_not_dropped(tmp_path, no_pause):
    so.record(_result(), CONFIG, tmp_path)
    series = _flat(T01=_series(until="2027-03-01"))
    del series["T02"]
    _run(tmp_path, FakeClient(series), "2027-05-17")
    detail = pd.read_csv(next(tmp_path.glob("ket_qua/*/tung_ma.csv")), encoding="utf-8-sig").query("nhom == 'CHINH'").set_index("ticker")
    assert detail.loc["T01", "status"] == "STOPPED_TRADING_BEFORE_EXIT" and detail.loc["T01", "return"] == pytest.approx(0.0)
    assert detail.loc["T02", "data_status"] == "MISSING_DATA"
    main = _totals(tmp_path).set_index("nhom").loc["CHINH"]
    assert (main.so_ma, main.so_ma_co_gia) == (8, 7)
    assert not main.duoc_tinh and main.ly_do_khong_tinh == "THIEU_GIA_QUA_NHIEU"  # 1 of 8 is above 10%


def test_a_download_error_postpones_the_score(tmp_path, no_pause, capsys):
    so.record(_result(), CONFIG, tmp_path)
    assert _run(tmp_path, FakeClient(_flat(), {"T03": TimeoutError("slow")}), "2027-05-17") == 1
    assert "TimeoutError: slow" in capsys.readouterr().out and not (tmp_path / "ket_qua").exists()
    refused = FakeClient(_flat(), {"T03": SourceHTTPError("u", 429, "too many")})
    assert _run(tmp_path, refused, "2027-05-17") == 1
    assert refused.calls == ["VNINDEX", "T00", "T01", "T02", "T03"]  # refused once, nothing asked afterwards
    assert _run(tmp_path, FakeClient(_flat()), "2027-05-18") == 0


def test_todays_unfinished_session_is_never_used():
    frame = pd.DataFrame({"time": ["2027-05-13 07:00:00", "2027-05-14 07:00:00"], "close": [1.0, 2.0]})
    assert cham.finished_sessions(frame, "2027-05-14").close.tolist() == [1.0]


def test_the_first_score_is_the_one_that_counts(tmp_path, no_pause):
    so.record(_result(), CONFIG, tmp_path)
    _run(tmp_path, FakeClient(_flat()), "2027-05-17")
    _run(tmp_path, FakeClient(_flat(T01=_series(rate=0.01))), "2027-05-18", "--do-lai")
    assert len(list(tmp_path.glob("ket_qua/*"))) == 2
    assert cham.past_results(tmp_path).loi_nhuan.abs().max() == pytest.approx(0.0)


def test_a_reference_run_is_scored_but_not_counted(tmp_path, no_pause):
    so.record(_result(as_of="2027-01-20", quarter="2026Q3"), CONFIG, tmp_path)
    _run(tmp_path, FakeClient(_flat()), "2027-05-17")
    totals = _totals(tmp_path)
    assert not totals.duoc_tinh.any() and set(totals.ly_do_khong_tinh) == {"KHONG_PHAI_LAN_CHINH_THUC"}


def _history(diffs, trimmed=None, months=12):
    return pd.DataFrame({"nhom": cham.DIFF, "horizon_months": months, "duoc_tinh": True, "so_ma": 4, "loi_nhuan": diffs,
                         "loi_nhuan_bo_ma_tot_nhat": trimmed or diffs})


def test_verdict_waits_for_eight_runs_then_applies_the_fixed_rule():
    good = [0.05, 0.05, 0.05, 0.05, 0.05, -0.01, -0.01, -0.01]  # 5 of 8 = 62.5%
    assert cham.verdict(_history(good[:7]), CONFIG)[0] == "CHUA_DU"
    assert cham.verdict(_history(good, months=6), CONFIG)[0] == "CHUA_DU"
    assert cham.verdict(_history(good), CONFIG)[0] == "DAT"
    assert cham.verdict(_history(good, trimmed=[-0.01] * 8), CONFIG)[0] == "KHONG_DAT"
    assert cham.verdict(_history([0.5, 0.5, 0.5, 0.5, -0.01, -0.01, -0.01, -0.01]), CONFIG)[0] == "KHONG_DAT"  # 50% wins
    assert cham.verdict(pd.DataFrame(), CONFIG)[0] == "CHUA_DU"


def test_client_closes_parses_the_real_kbs_shape(monkeypatch):
    """Row shapes copied from KBS answers on 2026-12-24: the newest index row carries strings, older ones numbers."""
    rows = [{"t": "2026-12-24 07:00", "o": "1593.26", "h": "1605.59", "l": "1566.05", "c": "1571.11", "v": "685566418.0"},
            {"t": "2026-12-23 07:00", "o": 1613.11, "h": 1619.59, "l": 1598.58, "c": 1605.59, "v": 342263265}]
    client, asked = DirectClient(), []

    def answer(url, params=None, headers=None):
        asked.append(url.rsplit("investment/", 1)[1])
        return {"symbol": "X", "data_day": [] if "ZZZ" in url else rows}

    monkeypatch.setattr(client, "get_json", answer)
    assert client.closes("VNINDEX", "2026-12-01", "2026-12-24", index=True).close.tolist() == [1605.59, 1571.11]
    assert client.closes("HPG", "2026-12-01", "2026-12-24").close.tolist() == pytest.approx([1.60559, 1.57111])
    assert client.closes("ZZZ", "2026-12-01", "2026-12-24").empty
    assert asked == ["index/VNINDEX/data_day", "stocks/HPG/data_day", "stocks/ZZZ/data_day"]
