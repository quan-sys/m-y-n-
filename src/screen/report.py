"""Write one run folder: a short Vietnamese summary plus full technical detail."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pandas as pd

from src.screen.flags import FLAG_LABELS_VI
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


def summary_table(shortlist: pd.DataFrame, previous: set[str]) -> pd.DataFrame:
    if shortlist.empty:
        return pd.DataFrame(columns=list(SUMMARY_COLUMNS.values()))
    out = shortlist.copy()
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
    out["flag_text"] = out["flags"].fillna("").map(
        lambda text: "; ".join(FLAG_LABELS_VI.get(code, code) for code in text.split("|") if code)
    )
    out["status_vs_previous"] = ["GIỮ" if x in previous else "MỚI" for x in out["ticker"]] if previous else "LẦN ĐẦU"
    return out[list(SUMMARY_COLUMNS)].rename(columns=SUMMARY_COLUMNS)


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
    summary_table(result.shortlist, previous).to_csv(folder / "tom_tat.csv", index=False, encoding="utf-8-sig")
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
