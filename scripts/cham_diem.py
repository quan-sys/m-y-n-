"""Chấm điểm các danh sách đã ghi sổ, sau 3, 6 và 12 tháng (docs/SPEC_CHAM_DIEM_THAT.md).

    python scripts/cham_diem.py

Tự tìm kỳ đã đến hạn mà chưa đo. Kết quả nằm trong data/theo_doi/ket_qua/<ngày đo>/ ; mở tong_hop.csv bằng Excel.
"""
from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.screen.config import load_screen_config  # noqa: E402
from src.screen.direct_client import DirectClient  # noqa: E402
from src.screen.report import unique_run_dir  # noqa: E402
from src.theo_doi import cham, so  # noqa: E402
from src.theo_doi.dividends import UnverifiedDividend  # noqa: E402

ATTEMPTS = 3
LEAD_DAYS = 14  # start the download before the run date, long enough to cover the Tet closure
SHOWN = {"lan": "lan_chay", "horizon_months": "so_thang", "nhom": "danh_sach", "loi_nhuan": "loi_nhuan_%", "hon_ro": "hon_ro_%",
         "hon_vnindex": "hon_vnindex_%", "so_ma": "so_ma", "so_ma_co_gia": "so_ma_co_gia", "duoc_tinh": "duoc_tinh"}


def paced_fetch(client, pacing: float, index: bool = False):
    """Fixed pause before every call; retries passing failures, never a refusal by the provider."""
    def fetch(symbol: str, start: str, end: str) -> pd.DataFrame:
        for attempt in range(1, ATTEMPTS + 1):
            time.sleep(pacing)
            try:
                return client.closes(symbol, start, end, index=index)
            except Exception as error:
                if attempt == ATTEMPTS or getattr(error, "status", None) in (401, 403, 429):
                    raise
        raise AssertionError("unreachable")
    return fetch


def main(argv: list[str] | None = None, client=None, today: str | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    parser = argparse.ArgumentParser(description="Chấm điểm danh sách đã ghi sổ")
    parser.add_argument("--so-dir", type=Path, default=so.LEDGER_DIR)
    parser.add_argument("--do-lai", action="store_true", help="Đo lại cả kỳ đã đo; lần đo đầu vẫn là lần được tính")
    args = parser.parse_args(argv)
    config, today, client = load_screen_config(), today or so.today_vn(), client or DirectClient()
    pacing = float(config["FETCH_PACING_SECONDS"])

    try:
        entries = so.load_entries(args.so_dir)
    except so.LedgerChanged as error:
        print(f"DỪNG: {error}. Không chấm điểm trên sổ đã bị sửa.")
        return 2
    if not entries:
        print("Sổ chưa có lần chạy nào, chưa có gì để chấm.")
        return 0
    start = lambda day: (pd.Timestamp(day) - pd.Timedelta(days=LEAD_DAYS)).strftime("%Y-%m-%d")  # noqa: E731
    done = cham.past_results(args.so_dir)
    index = cham.finished_sessions(paced_fetch(client, pacing, index=True)("VNINDEX", start(entries[0]["as_of"]), today), today)
    waiting = cham.due(entries, index, done.iloc[0:0] if args.do_lai else done, today)
    if not waiting:
        print(f"Sổ có {len(entries)} lần chạy, chưa có kỳ nào đến hạn mà chưa đo.")
        return 0

    lists = {e["lan"]: pd.read_csv(e["folder"] / "danh_sach.csv", encoding="utf-8-sig") for e, _ in waiting}
    first_needed: dict[str, str] = {}
    for entry, _ in waiting:
        for ticker in lists[entry["lan"]].ticker.unique():
            first_needed[ticker] = min(first_needed.get(ticker, "9999"), start(entry["as_of"]))
    print(f"{len(waiting)} kỳ đến hạn, tải giá {len(first_needed)} mã.")
    prices, errors = cham.download(first_needed, today, paced_fetch(client, pacing))
    details, totals, postponed = [], [], 0
    for entry, months in waiting:
        failed = sorted(set(lists[entry["lan"]].ticker) & set(errors))
        if failed:  # a download error is not "no price": score this one later instead of recording a hole for good
            postponed += 1
            print(f"HOÃN lần {entry['lan']}, {months} tháng: lỗi tải {len(failed)} mã, ví dụ {failed[0]}: {errors[failed[0]]}")
            continue
        try:
            rows = cham.score_run(entry, lists[entry["lan"]], months, prices, index, today)
        except UnverifiedDividend as error:
            postponed += 1
            print(f"HOÃN lần {entry['lan']}, {months} tháng: {error}")
            continue
        details.append(rows)
        totals.append(cham.summarize(entry, rows, config))
    if totals:
        folder = unique_run_dir(args.so_dir / so.RESULT_DIRNAME, today)
        folder.mkdir(parents=True)
        table = pd.concat(totals, ignore_index=True)
        pd.concat(details, ignore_index=True).to_csv(folder / "tung_ma.csv", index=False, encoding="utf-8-sig", lineterminator="\n")
        table.to_csv(folder / "tong_hop.csv", index=False, encoding="utf-8-sig", lineterminator="\n")
        print(cham.verdict(cham.past_results(args.so_dir), config)[1])
        shown = table[list(SHOWN)].copy()
        for column in ("loi_nhuan", "hon_ro", "hon_vnindex"):
            shown[column] = (100 * pd.to_numeric(shown[column])).round(1)
        print(shown.rename(columns=SHOWN).to_string(index=False, na_rep=""))
        print(f"XONG. Mở {folder / 'tong_hop.csv'} để xem. Cần đưa thư mục này lên GitHub.")
    return 1 if postponed else 0


if __name__ == "__main__":
    raise SystemExit(main())
