"""Score the recorded lists after 3, 6 and 12 months (docs/SPEC_CHAM_DIEM_THAT.md, 1C and 1D).

Entry and exit closes of a ticker always come from ONE download: the provider rewrites past closes after every dividend.
"""
from __future__ import annotations

from pathlib import Path
from typing import Any, Callable

import pandas as pd

from src.kiem_chung.adjustments import trimmed_mean
from src.kiem_chung.returns import HORIZON_MONTHS, entry_exit, pick_returns
from src.theo_doi.dividends import EVENTS, adjustment
from src.theo_doi.so import BASKET, H1, MAIN, RESULT_DIRNAME

DIFF = "H1_TRU_CHINH"
FINAL_MONTHS = 12
SOURCE = "KBS_adjusted_close|KBS_VNINDEX"
KEY = ["lan", "horizon_months"]


def finished_sessions(frame: pd.DataFrame, today: str) -> pd.DataFrame:
    """Drop today's row: during trading hours it is not a close yet."""
    return frame[frame["time"].astype(str).str[:10].lt(today)].reset_index(drop=True)


def past_results(root: Path) -> pd.DataFrame:
    """The FIRST score of every run and horizon. Later scores of the same one are kept on disk but never used."""
    parts = [pd.read_csv(p, encoding="utf-8-sig") for p in sorted((root / RESULT_DIRNAME).glob("*/tong_hop.csv"))]
    if not parts:
        return pd.DataFrame(columns=[*KEY, "nhom"])
    return pd.concat(parts, ignore_index=True).drop_duplicates([*KEY, "nhom"], keep="first")


def due(entries: list[dict[str, Any]], index: pd.DataFrame, done: pd.DataFrame, today: str) -> list[tuple[dict[str, Any], int]]:
    """(run, months) whose exit date has passed and which has no score yet."""
    sessions = pd.Index(index["time"].astype(str).str[:10]).sort_values()
    scored = set(zip(done["lan"].astype(str), done["horizon_months"].astype(int)))
    yesterday = (pd.Timestamp(today) - pd.Timedelta(days=1)).strftime("%Y-%m-%d")
    out = []
    for entry in entries:
        if sessions.empty or sessions[0] > entry["as_of"]:
            raise ValueError(f"VN-Index thiếu dữ liệu quanh ngày {entry['as_of']}, không xác định được phiên mua")
        for months in HORIZON_MONTHS:
            if (entry["lan"], months) not in scored and entry_exit(sessions, entry["as_of"], months, yesterday).status == "OK":
                out.append((entry, months))
    return out


def score_run(entry: dict[str, Any], picks: pd.DataFrame, months: int, prices: dict[str, pd.DataFrame], index: pd.DataFrame,
              today: str) -> pd.DataFrame:
    """One row per list and ticker, with the entry and exit close used."""
    yesterday = (pd.Timestamp(today) - pd.Timedelta(days=1)).strftime("%Y-%m-%d")
    rows = pick_returns(prices, index, sorted(picks.ticker.unique()), entry["as_of"], yesterday)
    rows = rows[rows.horizon_months.eq(months)].copy()

    def closes(row) -> tuple[float | None, float | None]:
        if pd.isna(row["return"]):
            return None, None
        frame = prices[row.ticker]
        held = frame[frame.time.astype(str).str[:10].between(row.entry_date, row.exit_date)].dropna(subset=["close"]).sort_values("time")
        return float(held.close.iloc[0]), float(held.close.iloc[-1])

    used = [closes(row) for _, row in rows.iterrows()]
    rows["gia_mua"], rows["gia_ban"] = [u[0] for u in used], [u[1] for u in used]
    sources = {}
    for i, row in rows[rows.ticker.isin(EVENTS) & rows["return"].notna()].iterrows():
        history = prices[row.ticker]
        last = history.loc[history.close.notna(), "time"].astype(str).str[:10]
        actual_exit = last[last <= row.exit_date].max()
        factor, evidence = adjustment(row.ticker, history, row.entry_date, actual_exit)
        if evidence:
            cost = row.gia_mua * factor
            gain = row.gia_ban / cost - 1
            rows.loc[i, ["gia_mua", "return", "excess_return"]] = [cost, gain, gain - row.index_return]
            sources[row.ticker] = f"{SOURCE}|{evidence}"
    rows = picks[["nhom", "ticker"]].merge(rows, on="ticker", validate="many_to_one")
    rows.insert(0, "lan", entry["lan"])
    rows["source"] = rows.ticker.map(lambda ticker: sources.get(ticker, SOURCE))
    rows["as_of"] = today
    rows["data_status"] = rows["return"].isna().map({True: "MISSING_DATA", False: "OK"})
    return rows


def summarize(entry: dict[str, Any], rows: pd.DataFrame, config: dict[str, Any]) -> pd.DataFrame:
    """Equal-weight return of each list against the basket and VN-Index, plus one line for H1 minus the main list."""
    lists = {name: g for name, g in rows.groupby("nhom")}
    missing = {name: float(g["return"].isna().mean()) for name, g in lists.items()}
    reasons = []
    if not entry["chinh_thuc"]:
        reasons.append("KHONG_PHAI_LAN_CHINH_THUC")
    if set(lists) != {MAIN, H1, BASKET}:
        reasons.append("THIEU_DANH_SACH")
    if any(share > float(config["TRACK_MAX_MISSING_SHARE"]) for share in missing.values()):
        reasons.append("THIEU_GIA_QUA_NHIEU")
    index_return = rows.index_return.dropna().iloc[0]
    basket = lists[BASKET]["return"].mean() if BASKET in lists else None
    out = []
    for name in (MAIN, H1, BASKET):
        if name not in lists:
            continue
        g = lists[name]
        mean = g["return"].mean()
        out.append({"nhom": name, "so_ma": len(g), "so_ma_co_gia": int(g["return"].notna().sum()), "loi_nhuan": mean,
                    "loi_nhuan_bo_ma_tot_nhat": trimmed_mean(g["return"]), "vnindex": index_return,
                    "hon_vnindex": mean - index_return, "hon_ro": None if basket is None or name == BASKET else mean - basket})
    if MAIN in lists and H1 in lists:
        old, new = (next(r for r in out if r["nhom"] == n) for n in (MAIN, H1))
        both_trimmed = None not in (old["loi_nhuan_bo_ma_tot_nhat"], new["loi_nhuan_bo_ma_tot_nhat"])
        out.append({"nhom": DIFF, "so_ma": len(set(lists[H1].ticker) ^ set(lists[MAIN].ticker)),
                    "loi_nhuan": new["loi_nhuan"] - old["loi_nhuan"],
                    "loi_nhuan_bo_ma_tot_nhat": new["loi_nhuan_bo_ma_tot_nhat"] - old["loi_nhuan_bo_ma_tot_nhat"] if both_trimmed else None})
    frame = pd.DataFrame(out)
    first = rows.iloc[0]
    for position, (column, value) in enumerate({"lan": entry["lan"], "quy_bctc": entry["quy_bctc"], "horizon_months": first.horizon_months,
                                                "entry_date": first.entry_date, "exit_date": first.exit_date}.items()):
        frame.insert(position, column, value)
    frame["duoc_tinh"], frame["ly_do_khong_tinh"] = not reasons, "|".join(reasons)
    frame["commit"] = entry["code"]["commit"]
    frame["source"], frame["as_of"] = "|".join(dict.fromkeys("|".join(rows.source).split("|"))), first.as_of
    frame["data_status"] = "OK" if "THIEU_GIA_QUA_NHIEU" not in reasons else "MISSING_DATA"
    return frame


def download(symbols: dict[str, str], today: str, fetch: Callable[[str, str, str], pd.DataFrame]) -> tuple[dict[str, pd.DataFrame], dict[str, str]]:
    """One download per ticker from a few days before its earliest run. Returns (prices, errors verbatim)."""
    prices, errors = {}, {}
    for position, (ticker, start) in enumerate(sorted(symbols.items()), start=1):
        try:
            prices[ticker] = finished_sessions(fetch(ticker, start, today), today)
        except Exception as error:
            errors[ticker] = f"{type(error).__name__}: {error}"
            if getattr(error, "status", None) in (401, 403, 429):  # the provider asked us to stop
                errors.update({t: "NOT_ATTEMPTED_SOURCE_STOPPED" for t in symbols if t not in prices and t not in errors})
                break
        if position % 25 == 0:
            print(f"  giá: {position}/{len(symbols)}", flush=True)
    return prices, errors


def verdict(results: pd.DataFrame, config: dict[str, Any]) -> tuple[str, str]:
    """(code, sentence). No verdict before TRACK_MIN_RUNS official runs have a counted 12-month score."""
    need = int(config["TRACK_MIN_RUNS"])
    if results.empty or "duoc_tinh" not in results:
        rows = pd.DataFrame()
    else:
        rows = results[results.nhom.eq(DIFF) & results.horizon_months.eq(FINAL_MONTHS) & results.duoc_tinh.astype(bool)]
    if len(rows) < need:
        return "CHUA_DU", f"Chưa kết luận: mới có {len(rows)}/{need} lần chính thức đủ kết quả 12 tháng. Các số dưới đây chỉ để theo dõi."
    differ = rows[rows.so_ma.gt(0)]
    wins = float(differ.loi_nhuan.gt(0).mean()) if len(differ) else 0.0
    trimmed = rows.loi_nhuan_bo_ma_tot_nhat
    passed = rows.loi_nhuan.mean() > 0 and trimmed.notna().all() and trimmed.mean() > 0 and wins >= float(config["TRACK_MIN_WIN_RATE"])
    detail = (f"sau {len(rows)} lần, H1 hơn bản chính trung bình {100 * rows.loi_nhuan.mean():+.1f} điểm %, bỏ mã tốt nhất "
              f"{100 * trimmed.mean():+.1f} điểm %, thắng {100 * wins:.0f}% số lần hai bản khác nhau")
    if passed:
        return "DAT", f"H1 ĐẠT: {detail}. Bước tiếp là viết đề xuất đổi để duyệt, chưa tự đổi gì."
    return "KHONG_DAT", f"H1 KHÔNG ĐẠT: {detail}. Theo luật đã chốt thì ngừng theo dõi H1."
