"""Write one run folder: a short Vietnamese summary plus full technical detail."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pandas as pd

from src.screen.flags import CYCLE_FLAGS, FLAG_LABELS_VI
from src.screen.pipeline import RunResult

SUMMARY_COLUMNS = {
    "ticker": "ma",
    "exchange": "san",
    "icb2": "nganh",
    "price_vnd": "gia_vnd",
    "pe": "pe",
    "ebit_tev_pct": "ebit_tev_%",
    "selected_by_vi": "lot_theo",
    "quarter": "quy_du_lieu",
    "fscore_total": "f_score",
    "median_value_20d_ty": "gtgd_trung_vi_20p_ty",
    "cfo_to_npat": "cfo_tren_lnst_nam",
    "flag_text": "co_do",
    "status_vs_previous": "so_voi_lan_truoc",
}

# V3 (RANK_MODE NORMALIZED_V3): same first columns, plus normalized valuation, industry and cycle context.
SUMMARY_COLUMNS_V3 = {
    "ticker": "ma",
    "exchange": "san",
    "icb3_vi": "nganh",
    "norm_pe_r": "pe_ln_binh_quan_5n",
    "pe": "pe_4_quy",
    "norm_ebit_tev_pct": "ebit_tev_binh_quan_%",
    "ebit_tev_pct": "ebit_tev_4_quy_%",
    "ttm_to_norm_r": "ln_4_quy_gap_binh_quan",
    "cheaper_vs_industry": "re_hon_trung_vi_nganh_%",
    "norm_years_used": "so_nam_binh_quan",
    "price_vnd": "gia_vnd",
    "quarter": "quy_du_lieu",
    "fscore_total": "f_score",
    "median_value_20d_ty": "gtgd_trung_vi_20p_ty",
    "cfo_to_npat": "cfo_tren_lnst_nam",
    "flag_text": "co_do",
    "context_text": "boi_canh_chu_ky",
    "status_vs_previous": "so_voi_lan_truoc",
}
NEAR_MISS_EXTRA = {"near_miss_reason_vi": "ly_do_chua_lot"}
NEAR_MISS_REASON_VI = {
    "GIOI_HAN_SO_MA_MOI_NGANH": "Ngành đã đủ số mã tối đa",
    "VUOT_SAN_PE_CHUAN_HOA": "P/E bình quân 5 năm cao hơn sàn",
    "NGOAI_TOP_DANH_SACH": "Ngoài số mã tối đa của danh sách",
}


def unique_run_dir(root: Path, as_of: str) -> Path:
    candidate = root / as_of
    suffix = 2
    while candidate.exists():
        candidate = root / f"{as_of}_{suffix}"
        suffix += 1
    return candidate


def previous_shortlist(root: Path, current: Path) -> tuple[set[str], str]:
    runs = sorted(p for p in root.iterdir() if p.is_dir() and p != current and (p / "tom_tat.csv").exists()) if root.exists() else []
    if not runs:
        return set(), ""
    last = runs[-1]
    frame = pd.read_csv(last / "tom_tat.csv", encoding="utf-8-sig")
    return set(frame["ma"].astype(str)), last.name


def _num(value: Any) -> float | None:
    number = pd.to_numeric(value, errors="coerce")
    return None if pd.isna(number) else float(number)


def _labels(text: Any, keep) -> str:
    codes = [code for code in str(text if isinstance(text, str) else "").split("|") if code and keep(code)]
    return "; ".join(FLAG_LABELS_VI.get(code, code) for code in codes)


def summary_table(shortlist: pd.DataFrame, previous: set[str], v3: bool = False, near_miss: bool = False) -> pd.DataFrame:
    columns = dict(SUMMARY_COLUMNS_V3 if v3 else SUMMARY_COLUMNS)
    if near_miss:
        columns.pop("status_vs_previous", None)
        columns.update(NEAR_MISS_EXTRA)
    if shortlist.empty:
        return pd.DataFrame(columns=list(columns.values()))
    out = shortlist.copy()
    if v3:
        r = lambda value, digits: None if _num(value) is None else round(_num(value), digits)  # noqa: E731
        out["norm_pe_r"] = [r(x, 1) for x in out["norm_pe"]]
        out["norm_ebit_tev_pct"] = [None if _num(x) is None else round(100 * _num(x), 1) for x in out["norm_ebit_tev"]]
        out["ttm_to_norm_r"] = [r(x, 2) for x in out["ttm_to_norm_earnings"]]
        out["cheaper_vs_industry"] = [None if r(x, 0) is None else int(round(_num(x))) for x in out.get("cheaper_than_industry_pct", [None] * len(out))]
        out["icb3_vi"] = out.get("icb3_name", out.get("icb2"))
        out["context_text"] = out["flags"].map(lambda text: _labels(text, lambda c: c in CYCLE_FLAGS)) if "flags" in out else ""
        if near_miss:
            out["near_miss_reason_vi"] = [
                "Trượt cổng chất lượng: " + reason.split(":", 1)[1] if str(reason).startswith("TRUOT_CONG:") else NEAR_MISS_REASON_VI.get(reason, reason)
                for reason in out["near_miss_reason"]
            ]
    if "e_p" not in out:
        out["e_p"] = None
    if "selected_by" not in out:
        out["selected_by"] = ""
    ep = out["e_p"].map(_num)
    out["pe"] = [round(1 / x, 1) if x and x > 0 else None for x in ep]
    out["ebit_tev_pct"] = [round(100 * x, 1) if x is not None else None for x in out["ebit_tev"].map(_num)]
    out["selected_by_vi"] = out["selected_by"].str.replace("e_p", "E/P").str.replace("ebit_tev", "EBIT/TEV").str.replace("|", " + ", regex=False)
    median = out["median_value_20d_vnd"] if "median_value_20d_vnd" in out else out["adtv_20d_close_proxy_vnd"]
    out["median_value_20d_ty"] = [round(x / 1e9, 1) if x is not None else None for x in median.map(_num)]
    out["cfo_to_npat"] = [
        round(cfo / npat, 2) if cfo is not None and npat not in (None, 0) else None
        for cfo, npat in zip(out["annual_cfo"].map(_num), out["annual_npat"].map(_num))
    ]
    flags = out["flags"] if "flags" in out else pd.Series([""] * len(out), index=out.index)
    keep = (lambda c: c not in CYCLE_FLAGS) if v3 else (lambda c: True)
    out["flag_text"] = flags.map(lambda text: _labels(text, keep))
    out["status_vs_previous"] = ["GIỮ" if x in previous else "MỚI" for x in out["ticker"]] if previous else "LẦN ĐẦU"
    for key in columns:
        if key not in out:
            out[key] = None
    return out[list(columns)].rename(columns=columns)


def dropped_table(result: RunResult, previous: set[str]) -> pd.DataFrame:
    current = set(result.shortlist.ticker) if not result.shortlist.empty else set()
    gone = sorted(previous - current)
    reasons = result.coverage.set_index("ticker")["reject_reason"] if not result.coverage.empty else pd.Series(dtype=str)
    return pd.DataFrame({"ma": gone, "ly_do": [reasons.get(x, "KHÔNG CÒN TRONG DANH SÁCH NIÊM YẾT") for x in gone]})


def write_run(result: RunResult, runs_root: Path) -> Path:
    runs_root.mkdir(parents=True, exist_ok=True)
    folder = unique_run_dir(runs_root, result.as_of)
    previous, previous_name = previous_shortlist(runs_root, folder)
    folder.mkdir(parents=True)
    v3 = result.summary.get("rank_mode") == "NORMALIZED_V3"
    summary_table(result.shortlist, previous, v3=v3).to_csv(folder / "tom_tat.csv", index=False, encoding="utf-8-sig")
    if v3:
        summary_table(result.near_miss, set(), v3=True, near_miss=True).to_csv(folder / "suyt_lot.csv", index=False, encoding="utf-8-sig")
        result.industries.to_csv(folder / "nganh.csv", index=False, encoding="utf-8-sig")
        result.short_history.to_csv(folder / "lich_su_ngan.csv", index=False, encoding="utf-8-sig")
    dropped_table(result, previous).to_csv(folder / "rot_ra.csv", index=False, encoding="utf-8-sig")
    result.shortlist.to_csv(folder / "chi_tiet.csv", index=False, encoding="utf-8-sig")
    result.valuations.to_csv(folder / "dinh_gia_tat_ca.csv", index=False, encoding="utf-8-sig")
    result.coverage.to_csv(folder / "coverage.csv", index=False, encoding="utf-8-sig")
    result.gates.to_csv(folder / "annual_gates.csv", index=False, encoding="utf-8-sig")
    result.restatements.to_csv(folder / "restatements.csv", index=False, encoding="utf-8-sig")
    result.fetch_log.to_csv(folder / "fetch_log.csv", index=False, encoding="utf-8-sig")
    summary = {**result.summary, "previous_run": previous_name, "output_folder": str(folder)}
    (folder / "run_summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2, default=str), encoding="utf-8")
    return folder
