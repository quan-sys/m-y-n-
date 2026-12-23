"""Vòng 1 của docs/SPEC_HIEU_CHINH_VIET_NAM.md: thử từng thay đổi trên 243 mã đã lưu, giữ 12 tháng.

    python scripts/hieu_chinh.py                    # cả bốn thay đổi, chạy riêng
    python scripts/hieu_chinh.py --gop H2 H3        # chạy MỘT lần với các thay đổi đã đạt gộp lại

Kết quả: kiem_chung/<ngày chạy>/hieu_chinh*.csv. Không sửa bộ lọc.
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

from src.kiem_chung import adjustments as adj  # noqa: E402
from src.kiem_chung.archive_source import RepoArchive  # noqa: E402
from src.kiem_chung.replay import BASKET, run_on  # noqa: E402
from src.kiem_chung.returns import pick_returns  # noqa: E402
from src.screen.config import load_screen_config  # noqa: E402

FIRST, LAST = "2021-03-31", "2025-06-30"  # V3 needs three published years; twelve months of prices after
OLD_FIRST, OLD_LAST, OLD_SPLIT = "2010-12-31", "2018-12-31", "2015-01-01"
_archive: RepoArchive | None = None


def _load() -> RepoArchive:
    global _archive
    if _archive is None:
        _archive = RepoArchive.load()
    return _archive


def returns_12m(names: list[str], day: str) -> pd.DataFrame:
    archive = _load()
    start, end = (f"{pd.Timestamp(day) + pd.Timedelta(days=n):%Y-%m-%d}" for n in (-10, 400))
    index = archive.index[archive.index["time"].between(start, end)]
    prices = {t: s[s["time"].between(start, end)] for t, s in ((t, archive.adjusted(t)) for t in names)}
    out = pick_returns(prices, index, names, day, archive.last_session)
    return out[out.horizon_months.eq(12)][["ticker", "evaluation_date", "status", "return", "index_return"]]


def tables_on(day: str, folder: Path) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """The screener's own tables on ``day``; saved because one replay takes over a minute."""
    path = folder / f"{day}.pkl"
    if not path.exists():
        result = run_on(_load().at(day), day, load_screen_config())
        values = result.valuations.copy()
        values["high_ratio"] = [adj.high_ratio(_load().adjusted(t), day) for t in values.ticker]
        pd.to_pickle((values, result.gates, result.coverage), path)
    return pd.read_pickle(path)


def one_date(day: str, folder: Path, variants: dict[str, tuple[str, ...]]) -> pd.DataFrame:
    values, gates, coverage = tables_on(day, folder)
    config = load_screen_config()
    lists = {BASKET: values.loc[values.data_status.eq("OK"), "ticker"].tolist()}
    lists |= {name: adj.shortlist(values, gates, coverage, config, changes) for name, changes in variants.items()}
    rows = pd.DataFrame([{"phien_ban": k, "ticker": t} for k, names in lists.items() for t in names])
    return rows.merge(returns_12m(sorted(set(rows.ticker)), day), on="ticker", validate="many_to_one")


def old_prices_on(day: str) -> dict[str, object]:
    """H3 alone on 2010-2019 prices: liquid names without the third furthest from its high, minus all liquid names."""
    config, ratios = load_screen_config(), {}
    for t, frame in _load().prices.items():
        past = frame[frame.date.le(day)].tail(int(config["LIQ_WINDOW_SESSIONS"]))
        if len(past) and (pd.Timestamp(day) - pd.Timestamp(past.date.iloc[-1])).days <= 10:
            if (past.raw_close * past.volume * 1000).median() >= float(config["LIQ_MIN_MEDIAN_VALUE_VND"]):
                ratios[t] = adj.high_ratio(_load().adjusted(t), day)
    ratios = {t: r for t, r in ratios.items() if r is not None}
    result = returns_12m(sorted(ratios), day).set_index("ticker")["return"]
    kept = sorted(set(ratios) - adj.far_from_high(pd.Series(ratios)))
    a, b = adj.trimmed_mean(result.reindex(kept)), adj.trimmed_mean(result)
    return {"evaluation_date": day, "so_ma": len(ratios), "so_ma_giu": len(kept), "giu": a, "tat_ca": b,
            "chenh": None if a is None or b is None else a - b}


def _days(first: str, last: str) -> list[str]:
    return [d.strftime("%Y-%m-%d") for d in pd.date_range(first, last, freq="QE")]


def main(argv=None) -> int:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    p = argparse.ArgumentParser(description="Thử các thay đổi rút ra từ nghiên cứu Việt Nam")
    p.add_argument("--workers", type=int, default=4)
    p.add_argument("--gop", nargs="+", choices=list(adj.CHANGES), help="chạy một danh sách gộp các thay đổi này")
    p.add_argument("--out", type=Path, default=ROOT / "kiem_chung" / date.today().isoformat())
    args = p.parse_args(argv)
    folder = args.out / "bang_goc"
    folder.mkdir(parents=True, exist_ok=True)
    variants = {adj.BASE: ()} | ({"+".join(args.gop): tuple(args.gop)} if args.gop else {h: (h,) for h in adj.CHANGES})
    days, parts = _days(FIRST, LAST), []
    with ProcessPoolExecutor(max_workers=args.workers) as pool:
        for day, part in zip(days, pool.map(one_date, days, [folder] * len(days), [variants] * len(days))):
            parts.append(part)
            print(f"  {len(parts)}/{len(days)}: xong {day}", flush=True)
        old = None if args.gop else pd.DataFrame(list(pool.map(old_prices_on, _days(OLD_FIRST, OLD_LAST), chunksize=3)))
    rows = pd.concat(parts, ignore_index=True)
    diffs = adj.compare(rows, _load().tickers)
    result = adj.verdict(diffs)
    outputs = {"hieu_chinh_tung_ma": rows, "hieu_chinh_tung_lan": diffs, "hieu_chinh": result}
    if old is not None:
        old["giai_doan"] = old.evaluation_date.lt(OLD_SPLIT).map({True: "2010-2014", False: "2015-2018"})
        outputs["hieu_chinh_h3_2010_2019"] = old
        print(old.groupby("giai_doan").chenh.agg(["size", "mean", lambda s: s.gt(0).mean()]).to_string())
    suffix = "_gop" if args.gop else ""
    for name, frame in outputs.items():
        missing = frame["return"].isna() if "return" in frame else frame["chenh"].isna() if "chenh" in frame else pd.Series(False, index=frame.index)
        frame["data_status"] = missing.map({True: "MISSING_DATA", False: "OK"})
        frame["source"], frame["as_of"] = "repo_saved_vnstock_VCI", _load().last_session
        frame.to_csv(args.out / f"{name}{suffix}.csv", index=False, encoding="utf-8-sig")
    print(result.to_string())
    print(f"XONG. Mở {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
