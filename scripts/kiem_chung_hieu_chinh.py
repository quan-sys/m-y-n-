"""Đo sai số của cách ước tính giá gốc (vốn hoá quá khứ) trước khi dùng nó trong kiểm chứng quá khứ.

    python scripts/kiem_chung_hieu_chinh.py              # toàn bộ mã có giá gốc dựng lại (độ tin cậy OK)
    python scripts/kiem_chung_hieu_chinh.py --limit 20   # thử nhanh

So sánh giá gốc ước tính (src/kiem_chung/market_cap.py) với giá gốc đã dựng lại trong repo
(data/price_history/2026-07-24/deadjusted_close.csv.gz, chỉ các ngày có adjustment_confidence = OK),
tại cuối mỗi quý 2019–2026. In tỷ lệ điểm có sai số dưới 5%, 10%, 20%, tổng và theo năm.
docs/SPEC_KIEM_CHUNG_QUA_KHU.md mục 1B.
"""
from __future__ import annotations

import argparse
import json
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import pandas as pd  # noqa: E402

from src.kiem_chung.market_cap import annual_dividends_paid, estimate_raw_prices, quarterly_paid_in  # noqa: E402
from src.screen.config import load_screen_config  # noqa: E402
from src.screen.sources import LiveSource, SourceStopped  # noqa: E402

TRUTH = ROOT / "data" / "price_history" / "2026-07-24" / "deadjusted_close.csv.gz"


def full_adjusted_prices(source: LiveSource, ticker: str, as_of: str, cache: Path) -> pd.Series:
    """KBS adjusted closes 2018 -> as_of. Re-downloaded each day: a new dividend shifts the whole series."""
    path, meta = cache / f"{ticker}.csv", cache / f"{ticker}.meta.json"
    if path.exists() and meta.exists() and json.loads(meta.read_text()).get("fetched_on") == as_of:
        frame = pd.read_csv(path)
    else:
        frame = source._call(f"{ticker}:price_2018", source.client.price_history, ticker, "2018-01-01", as_of)
        cache.mkdir(parents=True, exist_ok=True)
        frame.to_csv(path, index=False)
        meta.write_text(json.dumps({"fetched_on": as_of, "source": "KBS data_day (adjusted)"}))
    days = pd.to_datetime(frame["time"]).dt.strftime("%Y-%m-%d")
    return pd.Series(pd.to_numeric(frame["close"], errors="coerce").values, index=pd.Index(days.values)).dropna().sort_index()


def main(argv=None) -> int:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    p = argparse.ArgumentParser()
    p.add_argument("--as-of", default=date.today().isoformat())
    p.add_argument("--limit", type=int, default=0)
    p.add_argument("--cache-dir", type=Path, default=ROOT / "data" / "cache" / "screen")
    args = p.parse_args(argv)

    config = load_screen_config()
    source = LiveSource(cache_dir=args.cache_dir, as_of=args.as_of, config=config)
    price_cache = args.cache_dir.parent / "kiem_chung" / "prices"
    truth = pd.read_csv(TRUTH)
    truth = truth[truth.adjustment_confidence.eq("OK")]
    tickers = sorted(truth.ticker.unique())
    if args.limit:
        tickers = tickers[: args.limit]
    quarter_ends = [d.strftime("%Y-%m-%d") for d in pd.date_range("2019-03-31", "2026-06-30", freq="QE")]
    rows, errors, items = [], [], {}
    for n, ticker in enumerate(tickers, 1):
        try:
            adj = full_adjusted_prices(source, ticker, args.as_of, price_cache)
            paid_in = quarterly_paid_in(source.quarterly(ticker, "balance_sheet"))
            dividends, item = annual_dividends_paid(source.annual(ticker).get("cash_flow"))
        except SourceStopped as stop:
            print(f"DỪNG: nguồn yêu cầu dừng ({stop}). Kết quả dưới đây chỉ gồm {n - 1} mã.")
            break
        except Exception as error:  # reported, never filled with invented numbers
            errors.append({"ticker": ticker, "error": f"{type(error).__name__}: {error}"})
            continue
        items[item or "(không thấy)"] = items.get(item or "(không thấy)", 0) + 1
        with_cash = estimate_raw_prices(adj, paid_in, dividends, cash_correction=True)
        no_cash = estimate_raw_prices(adj, paid_in, dividends, cash_correction=False)
        t = truth[truth.ticker.eq(ticker)].set_index("date")["raw_close"].sort_index()
        for d in quarter_ends:
            tt, ew, en = t[t.index <= d], with_cash[with_cash.index <= d], no_cash[no_cash.index <= d]
            if tt.empty or ew.empty or tt.index[-1] != ew.index[-1] or tt.index[-1] < (pd.Timestamp(d) - pd.Timedelta(days=10)).strftime("%Y-%m-%d"):
                continue
            rows.append({"ticker": ticker, "date": tt.index[-1], "raw_true": tt.iloc[-1],
                         "est_cash_corrected": ew.iloc[-1], "est_share_only": en.iloc[-1]})
        if n % 25 == 0:
            print(f"  {n}/{len(tickers)} mã")
    out_dir = ROOT / "runs" / f"kiem_chung_hieu_chinh_{args.as_of}"
    out_dir.mkdir(parents=True, exist_ok=True)
    frame = pd.DataFrame(rows)
    frame.to_csv(out_dir / "sai_so.csv", index=False, encoding="utf-8-sig")
    pd.DataFrame(errors).to_csv(out_dir / "loi.csv", index=False, encoding="utf-8-sig")
    if frame.empty:
        print("Không có điểm nào để so sánh.")
        return 1
    print(f"\nSo sánh {len(frame)} điểm, {frame.ticker.nunique()} mã. Lỗi tải: {len(errors)} mã. Khoản cổ tức dùng: {items}")
    for col, label in (("est_share_only", "Chỉ sửa số cổ phiếu"), ("est_cash_corrected", "Sửa số cổ phiếu + cổ tức tiền mặt")):
        err = (frame[col] / frame.raw_true - 1).abs()
        print(f"\n{label}: dưới 5%: {(err <= .05).mean():.0%} | dưới 10%: {(err <= .10).mean():.0%} | dưới 20%: {(err <= .20).mean():.0%} | trung vị tỷ lệ ước/thật: {(frame[col] / frame.raw_true).median():.3f}")
        by_year = frame.assign(_e=err <= .10, _y=frame.date.str[:4]).groupby("_y")["_e"].mean()
        print("  dưới 10% theo năm: " + ", ".join(f"{y}: {v:.0%}" for y, v in by_year.items()))
    print(f"\nChi tiết: {out_dir / 'sai_so.csv'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
