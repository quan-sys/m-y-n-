"""Chạy lại V3 (4 cổng) trên nhóm mã rộng hơn, dùng giá đóng cửa thật, giữ 12 tháng.

    python scripts/kiem_chung_mo_rong.py --du-lieu <thư mục đã tải> --nhom TAT_CA

--nhom: CU (243 mã đã lưu), MOI (chỉ mã tải thêm, chưa từng xem), TAT_CA. Kết quả: kiem_chung/<ngày>/mo_rong_<nhóm>*.csv.
"""
from __future__ import annotations

import argparse
import sys
from concurrent.futures import ProcessPoolExecutor
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import pandas as pd  # noqa: E402

from scripts import hieu_chinh as h  # noqa: E402
from src.kiem_chung import adjustments as adj  # noqa: E402
from src.kiem_chung.replay import BASKET  # noqa: E402
from src.kiem_chung.tables import period  # noqa: E402
from src.kiem_chung.wide_archive import WideArchive  # noqa: E402


def _start(folder: Path, pool: str) -> None:
    h._archive = WideArchive.load_wide(folder, pool)


def per_date(rows: pd.DataFrame) -> pd.DataFrame:
    """Equal-weight return per list and date, against the basket it was drawn from and VN-Index."""
    out = rows.groupby(["phien_ban", "evaluation_date"]).agg(
        so_ma=("return", "count"), loi_nhuan=("return", "mean"), vnindex=("index_return", "first")).reset_index()
    base = out[out.phien_ban.eq(BASKET)].set_index("evaluation_date")
    out["so_ma_ro"] = out.evaluation_date.map(base.so_ma)
    out["hon_ro"] = out.loi_nhuan - out.evaluation_date.map(base.loi_nhuan)
    out["hon_vnindex"] = out.loi_nhuan - out.vnindex
    out["giai_doan"] = out.evaluation_date.map(period)
    return out


def main(argv=None) -> int:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    p = argparse.ArgumentParser(description="V3 trên nhóm mã rộng hơn")
    p.add_argument("--du-lieu", type=Path, required=True)
    p.add_argument("--nhom", choices=["CU", "MOI", "TAT_CA"], default="TAT_CA")
    p.add_argument("--workers", type=int, default=4)
    p.add_argument("--out", type=Path, default=ROOT / "kiem_chung" / date.today().isoformat())
    args = p.parse_args(argv)
    folder = args.out / f"bang_goc_{args.nhom}"
    folder.mkdir(parents=True, exist_ok=True)
    days, parts = h._days(h.FIRST, h.LAST), []
    with ProcessPoolExecutor(args.workers, initializer=_start, initargs=(args.du_lieu, args.nhom)) as pool:
        for day, part in zip(days, pool.map(h.one_date, days, [folder] * len(days), [{adj.BASE: ()}] * len(days))):
            parts.append(part)
            print(f"  {len(parts)}/{len(days)}: xong {day}", flush=True)
    rows = pd.concat(parts, ignore_index=True)
    dates = per_date(rows)
    v3 = dates[dates.phien_ban.eq(adj.BASE)]
    summary = v3.groupby("giai_doan").agg(
        so_lan=("so_ma", "size"), ma_moi_lan=("so_ma", "mean"), ma_trong_ro=("so_ma_ro", "mean"), hon_ro=("hon_ro", "mean"),
        thang_ro=("hon_ro", lambda s: s.gt(0).mean()), hon_vnindex=("hon_vnindex", "mean"),
        thang_vnindex=("hon_vnindex", lambda s: s.gt(0).mean())).reset_index()
    rows["data_status"] = rows["return"].isna().map({True: "MISSING_DATA", False: "OK"})
    for name, frame in {"": summary, "_tung_lan": dates, "_tung_ma": rows}.items():
        if "data_status" not in frame:
            frame["data_status"] = "OK"
        frame["source"], frame["as_of"] = "VCI_statements|KBS_adjusted|CafeF_close", date.today().isoformat()
        frame.to_csv(args.out / f"mo_rong_{args.nhom}{name}.csv", index=False, encoding="utf-8-sig")
    print(summary.round(3).to_string())
    print(f"XONG. Mở {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
