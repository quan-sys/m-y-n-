"""Kiểm chứng quá khứ: chạy lại bộ lọc cuối mỗi quý bằng dữ liệu đã công bố lúc đó, rồi đo kết quả.

    python scripts/kiem_chung.py                    # dùng dữ liệu thật đã lưu trong repo, không cần mạng
    python scripts/kiem_chung.py --workers 2        # máy yếu thì giảm số tiến trình

Kết quả: kiem_chung/<ngày chạy>/ (lan_chon.csv, tung_ma.csv, bang_1..3.csv). docs/SPEC_KIEM_CHUNG_QUA_KHU.md.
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

from src.kiem_chung import tables, timing  # noqa: E402
from src.kiem_chung.archive_source import RepoArchive  # noqa: E402
from src.kiem_chung.replay import lists_on  # noqa: E402
from src.kiem_chung.returns import pick_returns  # noqa: E402
from src.screen.config import load_screen_config  # noqa: E402

FIRST, LAST = "2020-03-31", "2026-03-31"  # two published fiscal years needed; three months of prices after
_archive: RepoArchive | None = None


def _load() -> RepoArchive:
    global _archive
    if _archive is None:
        _archive = RepoArchive.load()
    return _archive


def measure(archive: RepoArchive, picks: pd.DataFrame, day: str) -> pd.DataFrame:
    """Outcomes for one date's fixed lists: returns, trough timing, and the signals known on the pick date."""
    names = sorted(picks.ticker.unique())
    # Every measure looks at most 12 months back or ahead; cutting the rest only makes it faster.
    start, end = (f"{pd.Timestamp(day) + pd.Timedelta(days=n):%Y-%m-%d}" for n in (-400, 400))
    index = archive.index[archive.index["time"].between(start, end)]
    prices = {t: s[s["time"].between(start, end)] for t, s in ((t, archive.adjusted(t)) for t in names)}
    facts = []
    for t in names:
        earnings = archive.earnings(t)
        a, b = timing.signal_turning(earnings, day), timing.signal_price_stopped_falling(prices[t], day)
        quarters = timing.earnings_trough(earnings, day)
        facts.append({"ticker": t, "quy_den_day_ln": quarters, "nhom_day": timing.trough_group(quarters),
                      **timing.price_trough(prices[t], day), "A": a, "B": b, "C": None if a is None or b is None else a and b})
    results = pick_returns(prices, index, names, day, archive.last_session).drop(columns="evaluation_date")
    return picks.merge(pd.DataFrame(facts), on="ticker").merge(results, on="ticker")


def one_date(day: str, folder: Path) -> pd.DataFrame:
    """Lists are saved before anything is measured, so an interrupted run continues where it stopped."""
    path = folder / f"{day}.csv"
    if not path.exists():
        lists_on(_load().at(day), day, load_screen_config()).to_csv(path, index=False, encoding="utf-8-sig")
    return measure(_load(), pd.read_csv(path), day)


def main(argv=None) -> int:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    p = argparse.ArgumentParser(description="Kiểm chứng quá khứ của bộ lọc")
    p.add_argument("--workers", type=int, default=4)
    p.add_argument("--out", type=Path, default=ROOT / "kiem_chung" / date.today().isoformat())
    args = p.parse_args(argv)
    folder = args.out / "danh_sach"
    folder.mkdir(parents=True, exist_ok=True)
    days = [d.strftime("%Y-%m-%d") for d in pd.date_range(FIRST, LAST, freq="QE")]
    parts = []
    with ProcessPoolExecutor(max_workers=args.workers) as pool:
        for day, part in zip(days, pool.map(one_date, days, [folder] * len(days))):
            parts.append(part)
            print(f"  {len(parts)}/{len(days)}: xong {day}", flush=True)
    rows = pd.concat(parts, ignore_index=True)
    lists = tables.list_returns(rows)
    outputs = {"tung_ma": rows, "lan_chon": lists, "bang_1_loi_the": tables.table_edge(lists),
               "bang_2_toi_muon": tables.table_timing(rows), "bang_3_tin_hieu": tables.table_signals(rows)}
    rows["data_status"] = rows.status.where(rows["return"].isna(), "OK")
    lists["data_status"] = "OK"
    for name, frame in outputs.items():
        frame["source"], frame["as_of"] = "repo_saved_vnstock_VCI", _load().last_session
        frame.to_csv(args.out / f"{name}.csv", index=False, encoding="utf-8-sig")
    print(rows.drop_duplicates(["phien_ban", "evaluation_date", "ticker", "horizon_months"]).status.value_counts().to_string())
    print(f"XONG. Mở {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
