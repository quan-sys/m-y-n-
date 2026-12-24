"""Tests for docs/SPEC_SCREENER_V3_CHU_KY.md.

All frames below are SYNTHETIC, built by hand for these tests (not real company data). They check the
behaviour of the formulas on these inputs; they do not prove real-world financial correctness.
"""
from __future__ import annotations

import pandas as pd
import pytest

from src.screen import normalized as norm
from src.screen.config import load_screen_config
from src.screen.flags import compute_flags

CONFIG = load_screen_config()


def _rows(ticker: str, years: dict[int, dict[str, float]], available: dict[int, str] | None = None) -> pd.DataFrame:
    out = []
    for fy, items in years.items():
        for item_id, value in items.items():
            out.append(
                {
                    "ticker": ticker,
                    "fiscal_year": str(fy),
                    "period_end": f"{fy}-12-31",
                    "available_from": (available or {}).get(fy, f"{fy + 1}-03-31"),
                    "item_id": item_id,
                    "value": value,
                }
            )
    return pd.DataFrame(out)


def _year(parent=100.0, npat=100.0, pbt=125.0, other=0.0, interest=-10.0, sales=1000.0, gross=200.0, paid_in=500.0, proceeds=0.0,
          fin_income=0.0, fin_expenses=-10.0, cash=0.0, st_invest=0.0):
    return {
        "attributable_to_parent_company": parent,
        "net_profit_loss_after_tax": npat,
        "net_accounting_profit_loss_before_tax": pbt,
        "net_other_income_expenses": other,
        "interest_expenses": interest,
        "financial_income": fin_income,
        "financial_expenses": fin_expenses,
        "cash_and_cash_equivalents": cash,
        "short_term_investments": st_invest,
        "net_sales": sales,
        "gross_profit": gross,
        "paid_in_capital": paid_in,
        "owners_equity": 1000.0,
        "short_term_borrowings": 100.0,
        "long_term_borrowings": 100.0,
        "proceeds_from_issue_of_shares": proceeds,
    }


def test_core_earnings_remove_other_income_after_tax_and_minority_share():
    # parent 80 of NPAT 100 (80%), other income 50: core = 80 - 50 * 0.8 * 0.8 = 48
    rows = _rows("AAA", {2025: _year(parent=80, npat=100, pbt=125, other=50, interest=-10)})
    m = norm.normalized_metrics(rows, "2026-12-13", {**CONFIG, "NORM_MIN_YEARS": 1, "NORM_MIN_YEARS_FULL": 1})
    assert m["norm_earnings_avg"] == pytest.approx(48.0)
    # EBIT core = PBT - other + |interest| = 125 - 50 + 10 = 85
    assert m["norm_ebit_avg"] == pytest.approx(85.0)


ONE_YEAR = {**CONFIG, "NORM_MIN_YEARS": 1, "NORM_MIN_YEARS_FULL": 1, "NORM_FINANCIAL_INCOME": "TRAN_TIEN_GUI", "NORM_CASH_YIELD_CAP": 0.05}


def _one(config=ONE_YEAR, **items):
    return norm.normalized_metrics(_rows("AAA", {2025: _year(**items)}), "2026-12-13", config)


def test_financial_income_above_deposit_yield_is_removed():
    # Net financial income 50, cash 200 + investments 200 may earn 5% = 20, so 30 is cut before tax.
    # Earnings = 100 - 30 * 0.8 = 76. EBIT = 125 + 10 - 50 = 85 (no financial income at all).
    m = _one(fin_income=50, cash=200, st_invest=200)
    assert m["norm_earnings_avg"] == pytest.approx(76.0)
    assert m["norm_ebit_avg"] == pytest.approx(85.0)
    assert m["norm_financial_removed_avg"] == pytest.approx(30.0)
    assert m["norm_financial_removed_share"] == pytest.approx(30 / 125)
    assert "BO_TC=" in m["norm_detail"]


def test_plausible_deposit_interest_stays_in_earnings_but_not_in_ebit():
    m = _one(fin_income=20, cash=200, st_invest=200)
    assert m["norm_earnings_avg"] == pytest.approx(100.0)
    assert m["norm_ebit_avg"] == pytest.approx(115.0)
    assert m["norm_financial_removed_avg"] == 0


def test_net_financial_loss_is_never_added_back():
    # Income 5, non-interest financial expenses 40 - 10 = 30: a net loss of 25 stays in both numbers.
    m = _one(fin_income=5, fin_expenses=-40)
    assert m["norm_earnings_avg"] == pytest.approx(100.0)
    assert m["norm_ebit_avg"] == pytest.approx(135.0)


def test_interest_larger_than_financial_expenses_does_not_raise_net_income():
    # Interest 10 > financial expenses 6 (seen in real filings): other expenses count as 0, not -4.
    m = _one(fin_income=50, fin_expenses=-6)
    assert m["norm_earnings_avg"] == pytest.approx(100 - 50 * 0.8)
    assert m["norm_ebit_avg"] == pytest.approx(85.0)


@pytest.mark.parametrize("item", ["financial_income", "financial_expenses", "cash_and_cash_equivalents", "short_term_investments"])
def test_year_missing_a_financial_input_is_not_used(item):
    year = _year(fin_income=50)
    del year[item]
    rows = _rows("AAA", {2025: year, 2024: _year()})
    assert norm.normalized_metrics(rows, "2026-12-13", ONE_YEAR)["norm_years"] == "2024"
    old = norm.normalized_metrics(rows, "2026-12-13", {**ONE_YEAR, "NORM_FINANCIAL_INCOME": "GIU_NGUYEN"})
    assert old["norm_years"] == "2024|2025"


def test_original_formula_is_kept_by_the_old_mode():
    m = _one({**ONE_YEAR, "NORM_FINANCIAL_INCOME": "GIU_NGUYEN"}, fin_income=50, cash=200)
    assert m["norm_earnings_avg"] == pytest.approx(100.0)
    assert m["norm_ebit_avg"] == pytest.approx(135.0)


def test_core_year_matches_the_spec_example_tig_2022():
    # Real figures, bn VND, rounded: Vietcap annual statements of TIG for 2022, fetched 2026-12-24.
    m = _one(parent=227.2, npat=221.3, pbt=275.9, other=-0.8, interest=-8.0, fin_income=195.4, fin_expenses=-8.0, cash=441.7)
    assert m["norm_earnings_avg"] == pytest.approx(85.5, abs=0.1)
    assert m["norm_ebit_avg"] == pytest.approx(89.3, abs=0.1)


def test_annual_rows_keep_the_financial_items():
    needed = {"financial_income", "financial_expenses", "cash_and_cash_equivalents", "short_term_investments"}
    assert needed <= {*norm.IS_ITEMS, *norm.BS_ITEMS}


def test_average_uses_latest_five_published_years_only():
    years = {y: _year(parent=float(y - 2018) * 10, npat=float(y - 2018) * 10) for y in range(2018, 2026)}
    rows = _rows("AAA", years)
    m = norm.normalized_metrics(rows, "2026-12-13", CONFIG)
    assert m["norm_years"] == "2021|2022|2023|2024|2025"
    assert m["norm_earnings_avg"] == pytest.approx((30 + 40 + 50 + 60 + 70) / 5)
    assert m["norm_status"] == "DU_LICH_SU"
    # Before 2025's statements are available (2026-03-31), 2025 must not be used: look-ahead guard.
    early = norm.normalized_metrics(rows, "2026-03-30", CONFIG)
    assert early["norm_years"] == "2020|2021|2022|2023|2024"


@pytest.mark.parametrize("n_years,status", [(5, "DU_LICH_SU"), (4, "LICH_SU_NGAN"), (3, "LICH_SU_NGAN"), (2, "THIEU_LICH_SU_CHUAN_HOA")])
def test_history_labels(n_years, status):
    rows = _rows("NEW", {2025 - i: _year() for i in range(n_years)})
    assert norm.normalized_metrics(rows, "2026-12-13", CONFIG)["norm_status"] == status


def test_missing_item_is_not_filled_with_zero():
    year = _year()
    del year["net_other_income_expenses"]
    rows = _rows("AAA", {2025: year, 2024: _year(), 2023: _year()})
    m = norm.normalized_metrics(rows, "2026-12-13", CONFIG)
    assert m["norm_years_used"] == 2
    assert m["norm_years"] == "2023|2024"


def test_ratios_and_ttm_gross_margin():
    row = {"market_cap_vnd": 1000.0, "tev": 1200.0, "norm_earnings_avg": 100.0, "norm_ebit_avg": 120.0,
           "ttm_net_sales": 500.0, "ttm_gross_profit": 150.0, "ttm_earnings_parent": 250.0}
    norm.add_normalized_ratios(row)
    assert row["norm_e_p"] == pytest.approx(0.1)
    assert row["norm_pe"] == pytest.approx(10.0)
    assert row["norm_ebit_tev"] == pytest.approx(0.1)
    assert row["ttm_gross_margin"] == pytest.approx(0.3)
    assert row["ttm_to_norm_earnings"] == pytest.approx(2.5)


def _valuation(ticker, e_p, ebit_tev, industry, pe=None, status="DU_LICH_SU", earn=1.0, cyclical=False):
    return {
        "ticker": ticker,
        "data_status": "OK",
        "norm_status": status,
        "norm_e_p": e_p,
        "norm_ebit_tev": ebit_tev,
        "norm_pe": pe if pe is not None else 1 / e_p,
        "norm_earnings_avg": earn,
        "norm_ebit_avg": earn,
        "icb3_name": industry,
        "icb2": industry,
        "eligibility_pass": True,
        "median_value_20d_vnd": 5e9,
        "cyclical_industry": cyclical,
    }


def _gates(tickers, failing=()):
    rows = []
    for t in tickers:
        bad = t in failing
        rows.append({"ticker": t, "sta_status": "SCORED", "high_accrual_flag": bad, "snoa_status": "SCORED",
                     "m_score_status": "SCORED", "m_score_flag": False, "distress_status": "SCORED",
                     "distress_high_risk": False, "fscore_status": "SCORED", "franchise_status": "SCORED"})
    return pd.DataFrame(rows)


def test_rank_caps_industry_and_applies_pe_floor():
    vals = pd.DataFrame(
        [_valuation(f"S{i}", 0.20 - i * 0.01, 0.20 - i * 0.01, "Vận tải") for i in range(5)]
        + [_valuation("X1", 0.10, 0.10, "Thực phẩm"), _valuation("X2", 0.05, 0.05, "Thực phẩm")]
    )
    gates = _gates(vals.ticker)
    shortlist, near, reasons = norm.rank_normalized(vals, set(vals.ticker), gates, {**CONFIG, "RANK_MAX_PER_INDUSTRY": 3})
    assert shortlist.ticker.tolist() == ["S0", "S1", "S2", "X1"]
    assert reasons["S3"] == "GIOI_HAN_SO_MA_MOI_NGANH"
    assert reasons["X2"] == "VUOT_SAN_PE_CHUAN_HOA"  # P/E 20 > 15
    assert set(near.ticker) == {"S3", "S4", "X2"}


def test_cap_zero_means_unlimited():
    vals = pd.DataFrame([_valuation(f"S{i}", 0.20 - i * 0.01, 0.20 - i * 0.01, "Vận tải") for i in range(5)])
    shortlist, _, _ = norm.rank_normalized(vals, set(vals.ticker), _gates(vals.ticker), {**CONFIG, "RANK_MAX_PER_INDUSTRY": 0})
    assert len(shortlist) == 5


def test_cyclical_label_never_changes_the_ranking():
    base = [_valuation(f"T{i}", 0.08 + i * 0.01, 0.12 - i * 0.005, f"N{i}") for i in range(8)]
    plain = pd.DataFrame(base)
    tagged = pd.DataFrame([{**r, "cyclical_industry": i % 2 == 0} for i, r in enumerate(base)])
    a, _, _ = norm.rank_normalized(plain, set(plain.ticker), _gates(plain.ticker), CONFIG)
    b, _, _ = norm.rank_normalized(tagged, set(tagged.ticker), _gates(tagged.ticker), CONFIG)
    assert a.ticker.tolist() == b.ticker.tolist()


def test_negative_average_and_short_history_are_not_ranked():
    vals = pd.DataFrame([
        _valuation("NEG", 0.2, 0.2, "A", earn=-5.0),
        _valuation("NEW", 0.2, 0.2, "B", status="THIEU_LICH_SU_CHUAN_HOA"),
        _valuation("OK1", 0.1, 0.1, "C"),
    ])
    shortlist, _, reasons = norm.rank_normalized(vals, set(vals.ticker), _gates(vals.ticker), CONFIG)
    assert shortlist.ticker.tolist() == ["OK1"]
    assert reasons["NEG"] == "LN_BINH_QUAN_AM"
    assert reasons["NEW"] == "THIEU_LICH_SU_CHUAN_HOA"


def test_gate_failure_goes_to_near_miss_with_gate_name():
    vals = pd.DataFrame([_valuation("G1", 0.2, 0.2, "A"), _valuation("G2", 0.1, 0.1, "B")])
    gates = _gates(vals.ticker, failing={"G1"})
    shortlist, near, reasons = norm.rank_normalized(vals, {"G2"}, gates, CONFIG)
    assert shortlist.ticker.tolist() == ["G2"]
    assert reasons["G1"] == "TRUOT_CONG:STA"
    assert near.ticker.tolist() == ["G1"]


def test_industry_groups_merge_small_icb3_into_icb2():
    frame = pd.DataFrame({
        "icb3_name": ["Vận tải"] * 4 + ["Kim loại"],
        "icb2_name": ["Hàng & Dịch vụ Công nghiệp"] * 4 + ["Tài nguyên Cơ bản"],
    })
    groups = norm.industry_groups(frame, 4).tolist()
    assert groups[:4] == ["Vận tải"] * 4
    assert groups[4] == "Tài nguyên Cơ bản (gộp)"


def test_industry_codes_keep_leading_zero_and_cyclical_prefix():
    industries = pd.DataFrame([
        {"symbol": "PVS", "icb_level": 2, "icb_code": 500, "icb_name": "Dầu khí"},
        {"symbol": "PVS", "icb_level": 3, "icb_code": 570, "icb_name": "Thiết bị"},
        {"symbol": "PVS", "icb_level": 4, "icb_code": 573, "icb_name": "Dịch vụ"},
        {"symbol": "VNM", "icb_level": 2, "icb_code": "3500", "icb_name": "Thực phẩm"},
        {"symbol": "VNM", "icb_level": 3, "icb_code": "3570", "icb_name": "SX thực phẩm"},
        {"symbol": "VNM", "icb_level": 4, "icb_code": "3577", "icb_name": "Thực phẩm"},
    ])
    codes = norm.industry_codes(industries).set_index("ticker")
    assert codes.loc["PVS", "icb2_code"] == "0500"
    prefixes = CONFIG["CYCLICAL_ICB_CODES"]
    assert norm.is_cyclical(codes.loc["PVS", ["icb2_code", "icb3_code", "icb4_code"]], prefixes)
    assert not norm.is_cyclical(codes.loc["VNM", ["icb2_code", "icb3_code", "icb4_code"]], prefixes)


def _flag_row(**extra):
    row = {"norm_status": "DU_LICH_SU", "quarter": "2026Q3", "expected_quarter": "2026Q3", "price_vnd": 20000}
    row.update(extra)
    return row


def test_cycle_flags():
    peak, _ = compute_flags(_flag_row(ttm_gross_margin=0.30, norm_gross_margin_avg=0.20), CONFIG)
    assert "DINH_CHU_KY" in peak and "DAY_CHU_KY" not in peak
    small, _ = compute_flags(_flag_row(ttm_gross_margin=0.039, norm_gross_margin_avg=0.02), CONFIG)
    assert "DINH_CHU_KY" not in small  # ratio 1.95 but only 1.9 points higher
    trough, _ = compute_flags(_flag_row(ttm_gross_margin=0.10, norm_gross_margin_avg=0.20), CONFIG)
    assert "DAY_CHU_KY" in trough
    gap, _ = compute_flags(_flag_row(ttm_earnings_parent=250.0, norm_earnings_avg=100.0), CONFIG)
    assert "LN_HIEN_TAI_GAP_BINH_QUAN" in gap
    dil, _ = compute_flags(_flag_row(paid_in_growth_window=0.5, share_issue_proceeds_to_equity=0.25), CONFIG)
    assert "PHAT_HANH_NHIEU" in dil
    bonus, _ = compute_flags(_flag_row(paid_in_growth_window=0.5, share_issue_proceeds_to_equity=0.0), CONFIG)
    assert "PHAT_HANH_NHIEU" not in bonus  # stock dividend only, no cash raised
    esop, _ = compute_flags(_flag_row(paid_in_growth_window=0.5, share_issue_proceeds_to_equity=0.02), CONFIG)
    assert "PHAT_HANH_NHIEU" not in esop  # small employee issue
    labels, _ = compute_flags(_flag_row(norm_status="LICH_SU_NGAN", cyclical_industry=True), CONFIG)
    assert {"LICH_SU_NGAN", "NGANH_CHU_KY"} <= set(labels)


def test_v2_rows_without_normalized_columns_get_no_cycle_flags():
    raised, unchecked = compute_flags({"quarter": "2026Q3", "expected_quarter": "2026Q3", "price_vnd": 20000}, CONFIG)
    assert not set(raised) & {"DINH_CHU_KY", "NGANH_CHU_KY"}
    assert "DINH_CHU_KY" not in unchecked


def test_industry_estimate_is_labelled_and_reference_only():
    est = norm.industry_estimate({"ttm_net_sales": 1000.0, "market_cap_vnd": 500.0}, 0.1)
    assert est["data_status"] == "ESTIMATED_FROM_INDUSTRY"
    assert est["uoc_pe_theo_nganh"] == pytest.approx(5.0)


# ---------- end-to-end V3 run on the saved 2026-10-29 folder ----------
# Quarterly statements, prices and shares are the real saved 29/10 files. Annual statements come from the
# archived annual point-in-time table, which does NOT contain net_other_income_expenses, financial_income
# or financial_expenses: the fixture adds them as 0 (SYNTHETIC). This checks the wiring and the outputs, not real-world numbers.

from pathlib import Path  # noqa: E402

from src.screen.sources import ReplaySource  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
RUN_2026_10_29 = ROOT / "archive" / "runs" / "2026-10-29"
STATEMENT_NAMES = {"INCOME_STATEMENT": "income_statement", "BALANCE_SHEET": "balance_sheet", "CASH_FLOW": "cash_flow"}


class _AnnualReplay(ReplaySource):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        from src.screen.pipeline import ANNUAL_ARCHIVE, latest_archive_file

        self.annual_pit = pd.read_csv(latest_archive_file(ANNUAL_ARCHIVE, "annual_items_point_in_time.csv.gz"), dtype={"fiscal_year": str})

    def annual(self, ticker):
        rows = self.annual_pit[self.annual_pit.ticker.eq(ticker)]
        if rows.empty:
            return {}
        frames = {}
        for statement_type, name in STATEMENT_NAMES.items():
            part = rows[rows.statement_type.eq(statement_type)].copy()
            if statement_type == "INCOME_STATEMENT" and not part.empty:
                years = part.drop_duplicates("fiscal_year")
                missing = ("net_other_income_expenses", "financial_income", "financial_expenses")
                part = pd.concat([part, *(years.assign(item_id=item, value=0.0) for item in missing)], ignore_index=True)
            part["period_type"] = "ANNUAL"
            part["report_period"] = part["fiscal_year"]
            frames[name] = part
        return frames


@pytest.fixture(scope="module")
def v3_run():
    from src.screen.pipeline import load_manual_inputs, run

    source = _AnnualReplay(RUN_2026_10_29, "2026-10-29", legacy_liquidity=False)
    config = {**CONFIG, "INDUSTRY_TABLE_SCOPE": "LIQUID"}
    return run(source, as_of="2026-10-29", config=config, manual=load_manual_inputs(RUN_2026_10_29 / "manual_inputs"), log=lambda *_: None)


def test_v3_end_to_end_shortlist_respects_rules(v3_run):
    s = v3_run.shortlist
    assert v3_run.summary["rank_mode"] == "NORMALIZED_V3"
    assert 0 < len(s) <= CONFIG["RANK_SHORTLIST_SIZE"]
    assert s.groupby("icb3_name").size().max() <= CONFIG["RANK_MAX_PER_INDUSTRY"]
    assert (pd.to_numeric(s.norm_pe) <= CONFIG["RANK_MAX_NORM_PE"]).all()
    assert s.annual_gates_pass.eq(True).all()
    assert list(s.cheap_score) == sorted(s.cheap_score, reverse=True)
    cov = v3_run.coverage.set_index("ticker")
    assert (cov.loc[s.ticker, "reject_reason"] == "SELECTED").all()


def test_v3_end_to_end_outputs(v3_run, tmp_path):
    from src.screen.report import write_run

    folder = write_run(v3_run, tmp_path)
    tom_tat = pd.read_csv(folder / "tom_tat.csv", encoding="utf-8-sig")
    assert {"pe_ln_binh_quan_5n", "pe_4_quy", "boi_canh_chu_ky", "re_hon_trung_vi_nganh_%"} <= set(tom_tat.columns)
    nganh = pd.read_csv(folder / "nganh.csv", encoding="utf-8-sig")
    assert nganh.so_ma_trong_danh_sach.sum() == len(tom_tat)
    assert (folder / "suyt_lot.csv").exists() and (folder / "lich_su_ngan.csv").exists()
    # Cycle context is never mixed into the red-flag column.
    assert not tom_tat.co_do.fillna("").str.contains("ngành chu kỳ").any()
