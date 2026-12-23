"""The three result tables of the historical check (SPEC_KIEM_CHUNG 1C-1E)."""
from __future__ import annotations

import pandas as pd

from src.kiem_chung.replay import BASKET, VARIANTS

TEST_START = "2024-01-01"  # approved boundary: earlier dates are the design period
SIGNALS = {"Danh sách gốc": None, "A: lợi nhuận quay đầu": "A", "B: giá ngừng giảm": "B", "C: cả A và B": "C"}


def period(day: str) -> str:
    return "kiểm (từ 2024)" if day >= TEST_START else "thiết kế (trước 2024)"


def list_returns(rows: pd.DataFrame) -> pd.DataFrame:
    """Equal-weight return of each list and horizon, against VN-Index and against the basket it was drawn from."""
    ok = rows[rows["return"].notna()]
    out = ok.groupby(["phien_ban", "evaluation_date", "horizon_months"]).agg(
        so_ma=("ticker", "size"), loi_nhuan=("return", "mean"), vnindex=("index_return", "first")
    ).reset_index()
    base = out[out.phien_ban.eq(BASKET)].set_index(["evaluation_date", "horizon_months"]).loi_nhuan.rename("ro_thanh_khoan")
    out = out.join(base, on=["evaluation_date", "horizon_months"])
    out["hon_vnindex"] = out.loi_nhuan - out.vnindex
    out["hon_ro"] = out.loi_nhuan - out.ro_thanh_khoan
    out["giai_doan"] = out.evaluation_date.map(period)
    return out


def _summary(g: pd.DataFrame) -> dict[str, float]:
    return {
        "so_lan": len(g), "ma_moi_lan": g.so_ma.mean(), "hon_vnindex_tb": g.hon_vnindex.mean(),
        "hon_vnindex_trung_vi": g.hon_vnindex.median(), "ty_le_thang_vnindex": g.hon_vnindex.gt(0).mean(),
        "te_nhat": g.hon_vnindex.min(), "hon_ro_tb": g.hon_ro.mean(), "ty_le_thang_ro": g.hon_ro.gt(0).mean(),
    }


def table_edge(lists: pd.DataFrame) -> pd.DataFrame:
    keys = ["phien_ban", "giai_doan", "horizon_months"]
    return pd.DataFrame([{**dict(zip(keys, k)), **_summary(g)} for k, g in lists.groupby(keys)])


def table_timing(rows: pd.DataFrame) -> pd.DataFrame:
    """Names split by when their profit bottomed after the pick; 12-month results, with the basket as a yardstick."""
    d = rows[rows.horizon_months.eq(12) & rows["return"].notna() & rows.nhom_day.ne("MISSING_DATA")]
    six = rows[rows.horizon_months.eq(6)].set_index(["phien_ban", "evaluation_date", "ticker"])["excess_return"].rename("excess_6")
    d = d.join(six, on=["phien_ban", "evaluation_date", "ticker"])
    out = []
    for (variant, group), g in d.groupby(["phien_ban", "nhom_day"]):
        whole = d[d.phien_ban.eq(variant)]
        out.append({
            "phien_ban": variant, "nhom_day": group, "so_luot": len(g), "ty_trong": len(g) / len(whole),
            "hon_vnindex_6t_tb": g.excess_6.mean(), "hon_vnindex_12t_tb": g.excess_return.mean(),
            "hon_vnindex_12t_trung_vi": g.excess_return.median(), "ty_le_thua_vnindex": g.excess_return.lt(0).mean(),
            "ty_trong_trong_ma_thua": g.excess_return.lt(0).sum() / max(whole.excess_return.lt(0).sum(), 1),
            "giam_them_trung_vi": g.giam_them_12t.median(),
        })
    return pd.DataFrame(out)


def table_signals(rows: pd.DataFrame) -> pd.DataFrame:
    """Each list as it was versus the same list keeping only names with the signal."""
    basket = rows[rows.phien_ban.eq(BASKET)]
    out = []
    for variant in VARIANTS:
        for label, column in SIGNALS.items():
            part = rows[rows.phien_ban.eq(variant)]
            part = part if column is None else part[part[column].eq(True)]
            lists = list_returns(pd.concat([basket, part]))
            for (phase, months), g in lists[lists.phien_ban.eq(variant)].groupby(["giai_doan", "horizon_months"]):
                out.append({"phien_ban": variant, "tin_hieu": label, "giai_doan": phase, "horizon_months": months, **_summary(g)})
    return pd.DataFrame(out)
