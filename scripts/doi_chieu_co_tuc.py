"""Đối chiếu giá điều chỉnh hai đầu kỳ, không ghi vào sổ.

python scripts/doi_chieu_co_tuc.py SIP TV2 --tu 2026-07-01 --den 2026-12-31
Thêm --kbs-dir THU_MUC để đọc các tệp p_MA.csv (time,close) từ cùng đợt tải KBS.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import time
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import pandas as pd  # noqa: E402

from src.screen.config import load_screen_config  # noqa: E402
from src.screen.direct_client import DirectClient  # noqa: E402
from src.theo_doi.dividends import compare  # noqa: E402
from src.theo_doi.so import today_vn  # noqa: E402

CAFEF = "https://cafef.vn/du-lieu/Ajax/PageNew/DataHistory/PriceHistory.ashx"


def cafef_price(payload: dict, ticker: str, day: date) -> float:
    rows = payload["Data"]["Data"]
    found = [r for r in rows if r["Symbol"] == ticker and r["Ngay"] == day.strftime("%d/%m/%Y")]
    if len(found) != 1 or found[0].get("GiaDieuChinh") is None:
        raise ValueError(f"{ticker} {day}: missing or duplicate CafeF adjusted close")
    return float(found[0]["GiaDieuChinh"])


def main(argv=None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("tickers", nargs="+")
    parser.add_argument("--tu", type=date.fromisoformat, required=True)
    parser.add_argument("--den", type=date.fromisoformat, required=True)
    parser.add_argument("--kbs-dir", type=Path)
    args = parser.parse_args(argv)
    today = today_vn()
    if args.tu >= args.den or args.den.isoformat() >= today:
        parser.error("Chỉ dùng hai ngày khác nhau đã đóng cửa trước hôm nay.")
    if not all(re.fullmatch("[A-Z0-9]{3}", t) for t in args.tickers):
        parser.error("Mã cổ phiếu cần có ba chữ cái in hoa hoặc chữ số.")
    client = DirectClient()
    pacing = float(load_screen_config()["FETCH_PACING_SECONDS"])
    start, end = args.tu.isoformat(), args.den.isoformat()
    failed = False
    for ticker in dict.fromkeys(args.tickers):
        out = {"ticker": ticker, "start": start, "end": end, "as_of": today,
               "source": ("KBS_saved" if args.kbs_dir else "KBS") + "|CafeF"}
        try:
            if args.kbs_dir:
                prices = pd.read_csv(args.kbs_dir / f"p_{ticker}.csv")
            else:
                prices = client.closes(ticker, start, end)
            values = []
            for day in (args.tu, args.den):
                time.sleep(pacing)
                stamp = day.strftime("%m/%d/%Y")
                payload = client.get_json(CAFEF, {"Symbol": ticker, "StartDate": stamp,
                                                  "EndDate": stamp, "PageIndex": 1, "PageSize": 5})
                values.append(cafef_price(payload, ticker, day))
            out.update(compare(ticker, prices, start, end, *values))
        except Exception as error:
            status = "MISSING_DATA" if isinstance(error, (ValueError, KeyError, FileNotFoundError)) else "API_ERROR"
            out.update(data_status=status, reject_reason=f"{type(error).__name__}: {error}")
            if getattr(error, "status", None) in (401, 403, 429):
                print(json.dumps(out, ensure_ascii=False))
                return 2
        print(json.dumps(out, ensure_ascii=False, allow_nan=False), flush=True)
        failed |= out["data_status"] != "OK"
        if ticker != args.tickers[-1]:
            time.sleep(pacing)
    return int(failed)


if __name__ == "__main__":
    raise SystemExit(main())
