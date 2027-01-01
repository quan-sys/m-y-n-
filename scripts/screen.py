"""Chạy bộ lọc cổ phiếu bằng một lệnh.

    python scripts/screen.py                 # chạy với dữ liệu mới, ngày hôm nay
    python scripts/screen.py --as-of 2026-12-12
    python scripts/screen.py --replay archive/runs/2026-10-29 --as-of 2026-10-29   # tính lại lần chạy cũ, không cần mạng

Kết quả nằm trong runs/<ngày>/ ; mở tom_tat.csv bằng Excel.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.screen.config import load_screen_config  # noqa: E402
from src.screen.pipeline import load_manual_inputs, run  # noqa: E402
from src.screen.report import write_run  # noqa: E402
from src.screen.sources import LiveSource, ReplaySource, SourceStopped  # noqa: E402
from src.theo_doi import so  # noqa: E402


def _configure_console() -> None:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")


def main(argv: list[str] | None = None) -> int:
    _configure_console()
    parser = argparse.ArgumentParser(description="Bộ lọc cổ phiếu nghiên cứu (HOSE/HNX).")
    today = so.today_vn()
    parser.add_argument("--as-of", default=today, help="Ngày chạy, dạng YYYY-MM-DD")
    parser.add_argument("--replay", type=Path, help="Thư mục lần chạy đã lưu để tính lại ngoại tuyến")
    parser.add_argument(
        "--replay-new-liquidity",
        action="store_true",
        help="Khi tính lại lần chạy cũ: dùng quy tắc thanh khoản trung vị 20 phiên mới thay cho quy tắc 1 phiên cũ",
    )
    parser.add_argument("--runs-dir", type=Path, default=ROOT / "runs", help="Nơi ghi kết quả")
    parser.add_argument("--cache-dir", type=Path, default=ROOT / "data" / "cache" / "screen")
    parser.add_argument("--so-dir", type=Path, default=so.LEDGER_DIR, help="Sổ ghi danh sách để chấm điểm sau này")
    args = parser.parse_args(argv)

    config = load_screen_config()
    if args.replay:
        source = ReplaySource(args.replay, args.as_of, legacy_liquidity=not args.replay_new_liquidity)
        manual = load_manual_inputs(args.replay / "manual_inputs")
    else:
        source = LiveSource(cache_dir=args.cache_dir, as_of=args.as_of, config=config)
        manual = load_manual_inputs()
    if not so.skip_reason(args.as_of, today, bool(args.replay), config):
        try:
            source.verify_annual_source()
        except Exception as error:
            print(f"DỪNG trước khi ghi sổ, không xác nhận được chi phí lãi vay: {type(error).__name__}: {error}")
            return 2
    try:
        result = run(source, as_of=args.as_of, config=config, manual=manual)
    except SourceStopped as stop:
        print(f"DỪNG: nguồn dữ liệu yêu cầu dừng ({stop}). Dữ liệu đã tải nằm trong bộ nhớ đệm; chạy lại sau sẽ tiếp tục.")
        return 2
    except ValueError as error:
        print(f"DỪNG do dữ liệu không hợp lệ: {error}")
        return 2
    folder = write_run(result, args.runs_dir)
    s = result.summary
    print()
    print(f"XONG. Ngày {s['as_of']}: {s['listed_stocks']} mã niêm yết -> {s['in_scope']} trong phạm vi -> "
          f"{s['liquid']} qua thanh khoản -> {s['valuations_ok']} định giá được -> {s['shortlist_count']} mã trong danh sách.")
    print("Danh sách:", ", ".join(s["shortlist_tickers"]))
    if s.get("rank_mode") == "NORMALIZED_V3":
        print("Suýt lọt:", ", ".join(s.get("near_miss_tickers", [])))
        print(f"Bảng ngành: {s.get('industry_groups', 0)} nhóm ngành ({s.get('industry_table_status')}). Mở nganh.csv để xem.")
    print(f"Mở {folder / 'tom_tat.csv'} để xem.")
    return _record(result, config, args, today)


def _record(result, config, args, today: str) -> int:
    """Write the ledger last: the run itself is already saved, so a failure here loses nothing but is never silent."""
    if reason := so.skip_reason(args.as_of, today, bool(args.replay), config):
        print(f"Không ghi sổ chấm điểm: {reason}.")
        return 0
    try:
        folder, info = so.record(result, config, args.so_dir)
    except Exception as error:
        print(f"LỖI GHI SỔ CHẤM ĐIỂM: {type(error).__name__}: {error}. Kết quả lọc ở trên vẫn dùng được.")
        return 3
    kind = "lần chính thức của quý " + info["quy_bctc"] if info["chinh_thuc"] else "lần tham khảo, không tính vào kết luận"
    print(f"Đã ghi sổ chấm điểm ({kind}; {info['data_status']}): {folder}. Cần đưa thư mục này lên GitHub.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
