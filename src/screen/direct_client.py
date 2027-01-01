"""Direct client for the public Vietcap (VCI) and KBS web data used by the screener.

Owner decision 2026-12-13: vnstock < 6 stopped working on 2026-11-10 and vnstock 6 needs a broker
API key the owner does not have, so the screener reads the same public endpoints that vnstock 4.x
read. These are the websites' own data endpoints, not an official open API: they can change
without notice. Every response is checked for the expected shape and a mismatch raises
``SourceSchemaError`` instead of returning guessed data.

Output frames keep the shape the rest of the project already uses:
- statements: ``item, item_en, item_id, <period columns newest first>`` in raw VND, item_id is the
  snake_case of the English title, with the verified isa8 alias mapped to the legacy ID.
- price history: ``time, open, high, low, close, volume`` with prices in THOUSAND VND.
Standard library only (no new dependency).
"""
from __future__ import annotations

import http.cookiejar
import json
import re
import urllib.parse
import urllib.request
from datetime import date
from typing import Any

import pandas as pd

from src.screen.source_checks import INTEREST_IDS, interest_frame

VCI_IQ = "https://iq.vietcap.com.vn/api/iq-insight-service"
VCI_HANDSHAKE = "https://trading.vietcap.com.vn/priceboard"
KBS_IIS = "https://kbbuddywts.kbsec.com.vn/iis-server/investment"
SECTIONS = {"income_statement": "INCOME_STATEMENT", "balance_sheet": "BALANCE_SHEET", "cash_flow": "CASH_FLOW"}

BASE_HEADERS = {
    "Accept": "application/json, text/plain, */*",
    "Accept-Language": "vi-VN,vi;q=0.9,en-US;q=0.8,en;q=0.7",
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36",
}
VCI_HEADERS = {**BASE_HEADERS, "Referer": "https://trading.vietcap.com.vn/", "Origin": "https://trading.vietcap.com.vn"}


class SourceSchemaError(ValueError):
    """The provider answered, but not in the shape this client was written for."""


class SourceHTTPError(RuntimeError):
    def __init__(self, url: str, status: int, body: str) -> None:
        super().__init__(f"HTTP {status} from {url}: {body[:200]}")
        self.status = status


def snake_item_id(title_en: str) -> str:
    """'Net accounting profit/(loss) before tax' -> 'net_accounting_profit_loss_before_tax'."""
    text = str(title_en).lower().replace("'", "").replace("&", " and ")
    return re.sub(r"[^a-z0-9]+", "_", text).strip("_")


class DirectClient:
    def __init__(self, timeout: float = 30.0) -> None:
        self.timeout = timeout
        self.cookies = http.cookiejar.CookieJar()
        self.opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(self.cookies))
        self._vci_ready = False
        self._metrics: dict[str, dict[str, dict[str, str]]] = {}

    # ---------- HTTP ----------
    def get_json(self, url: str, params: dict[str, Any] | None = None, headers: dict[str, str] | None = None) -> Any:
        if params:
            url = f"{url}?{urllib.parse.urlencode(params)}"
        request = urllib.request.Request(url, headers=headers or BASE_HEADERS, method="GET")
        try:
            with self.opener.open(request, timeout=self.timeout) as response:
                body = response.read().decode("utf-8")
        except urllib.error.HTTPError as error:
            raise SourceHTTPError(url, error.code, error.read().decode("utf-8", "replace")) from error
        try:
            return json.loads(body)
        except json.JSONDecodeError as error:
            raise SourceSchemaError(f"NOT_JSON from {url}: {body[:200]}") from error

    def _vci_handshake(self) -> None:
        if self._vci_ready:
            return
        request = urllib.request.Request(VCI_HANDSHAKE, headers=VCI_HEADERS, method="GET")
        try:
            with self.opener.open(request, timeout=self.timeout) as response:
                response.read()
        except Exception:
            pass  # the statement calls report their own error if a session cookie was required
        self._vci_ready = True

    # ---------- VCI: industries ----------
    def industries(self) -> pd.DataFrame:
        payload = self.get_json(f"{VCI_IQ}/v2/company/search-bar", {"language": 1}, VCI_HEADERS)
        rows = payload.get("data") if isinstance(payload, dict) else None
        if not isinstance(rows, list):
            raise SourceSchemaError("VCI search-bar: missing data list")
        return parse_industries(rows)

    # ---------- VCI: statements ----------
    def _field_titles(self, ticker: str) -> dict[str, dict[str, str]]:
        if ticker not in self._metrics:
            payload = self.get_json(f"{VCI_IQ}/v1/company/{ticker}/financial-statement/metrics", headers=VCI_HEADERS)
            data = payload.get("data") if isinstance(payload, dict) else None
            if not isinstance(data, dict):
                raise SourceSchemaError(f"VCI metrics {ticker}: missing data")
            self._metrics[ticker] = parse_metrics(data)
        return self._metrics[ticker]

    def statement(self, ticker: str, op: str, period: str) -> pd.DataFrame:
        if op not in SECTIONS or period not in ("quarter", "year"):
            raise ValueError(f"unsupported statement request {op}/{period}")
        self._vci_handshake()
        titles = self._field_titles(ticker)
        payload = self.get_json(
            f"{VCI_IQ}/v1/company/{ticker}/financial-statement", {"section": SECTIONS[op]}, VCI_HEADERS
        )
        data = payload.get("data") if isinstance(payload, dict) else None
        if not isinstance(data, dict):
            raise SourceSchemaError(f"VCI statement {ticker}/{op}: missing data")
        rows = data.get("quarters" if period == "quarter" else "years")
        if not isinstance(rows, list):
            raise SourceSchemaError(f"VCI statement {ticker}/{op}: missing {period} list")
        if op == "income_statement":
            if any("isa8" in row for row in rows):
                title = titles.get("isa8", {}).get("item_en", "")
                if snake_item_id(title) not in INTEREST_IDS:
                    raise SourceSchemaError(f"VCI {ticker} {period}: unknown isa8 title {title!r}")
            elif any(snake_item_id(titles[f]["item_en"]) in INTEREST_IDS
                     for f in titles if any(f in row for row in rows)):
                raise SourceSchemaError(f"VCI {ticker} {period}: interest title without isa8")
        frame = statement_frame(rows, titles, period)
        return interest_frame(frame, ticker) if op == "income_statement" else frame

    # ---------- KBS ----------
    def listing(self) -> pd.DataFrame:
        payload = self.get_json(f"{KBS_IIS}/stock/search/data")
        rows = payload if isinstance(payload, list) else payload.get("data") if isinstance(payload, dict) else None
        if not isinstance(rows, list):
            raise SourceSchemaError("KBS stock/search/data: missing list")
        frame = pd.DataFrame(rows).rename(columns={"name": "organ_name", "nameEn": "en_organ_name", "index": "id"})
        missing = {"symbol", "exchange", "type"} - set(frame.columns)
        if missing:
            raise SourceSchemaError(f"KBS listing missing columns {sorted(missing)}")
        return frame

    def _day_rows(self, path: str, start: str, end: str) -> list[dict[str, Any]]:
        fmt = lambda iso: date.fromisoformat(iso).strftime("%d-%m-%Y")  # noqa: E731
        payload = self.get_json(f"{KBS_IIS}/{path}/data_day", {"sdate": fmt(start), "edate": fmt(end)})
        rows = payload.get("data_day") if isinstance(payload, dict) else None
        if not isinstance(rows, list):
            raise SourceSchemaError(f"KBS data_day {path}: missing data_day list")
        return rows

    def price_history(self, ticker: str, start: str, end: str) -> pd.DataFrame:
        return price_frame(self._day_rows(f"stocks/{ticker}", start, end))

    def closes(self, symbol: str, start: str, end: str, index: bool = False) -> pd.DataFrame:
        """``time, close`` for scoring. An answered but empty list gives an empty frame: the provider has no price.

        Stock closes are adjusted, in thousand VND; an index (``index=True``) stays in points.
        """
        rows = self._day_rows(f"{'index' if index else 'stocks'}/{symbol}", start, end)
        if not rows:
            return pd.DataFrame({"time": pd.Series(dtype=str), "close": pd.Series(dtype=float)})
        return price_frame(rows, divisor=1 if index else 1000)[["time", "close"]]

    def profile_shares(self, ticker: str) -> pd.DataFrame:
        payload = self.get_json(f"{KBS_IIS}/stockinfo/profile/{ticker}", {"l": 1})
        if not isinstance(payload, dict) or "KLCPLH" not in payload:
            raise SourceSchemaError(f"KBS profile {ticker}: missing KLCPLH (outstanding shares)")
        return pd.DataFrame(
            [{"symbol": ticker, "outstanding_shares": payload.get("KLCPLH"), "as_of_date": payload.get("AD", "")}]
        )


# ---------- pure parsers (unit-tested) ----------

def parse_industries(rows: list[dict[str, Any]]) -> pd.DataFrame:
    parsed = []
    for company in rows:
        for level in range(1, 5):
            icb = company.get(f"icbLv{level}")
            if isinstance(icb, dict) and icb.get("code"):
                parsed.append(
                    {
                        "symbol": company.get("code"),
                        "organ_name": company.get("name"),
                        "com_type_code": company.get("comTypeCode"),
                        "icb_level": level,
                        "icb_code": icb.get("code"),
                        "icb_name": icb.get("name"),
                    }
                )
    if not parsed:
        raise SourceSchemaError("VCI search-bar: no ICB rows")
    return pd.DataFrame(parsed).sort_values(["symbol", "icb_level"]).reset_index(drop=True)


def parse_metrics(data: dict[str, Any]) -> dict[str, dict[str, str]]:
    titles: dict[str, dict[str, str]] = {}
    for items in data.values():
        if not isinstance(items, list):
            continue
        for item in items:
            field = item.get("field")
            if field and item.get("titleEn"):
                titles[field] = {"item": item.get("titleVi") or "", "item_en": item["titleEn"]}
    if not titles:
        raise SourceSchemaError("VCI metrics: no field titles")
    return titles


def statement_frame(rows: list[dict[str, Any]], titles: dict[str, dict[str, str]], period: str) -> pd.DataFrame:
    if not rows:
        raise SourceSchemaError("VCI statement: empty period list")
    columns: dict[str, dict[str, Any]] = {}
    for row in rows:
        year, length = row.get("yearReport"), row.get("lengthReport")
        if year is None or length is None:
            raise SourceSchemaError("VCI statement: row without yearReport/lengthReport")
        year, length = int(year), int(length)
        if period == "quarter":
            if not 1 <= length <= 4:
                continue
            label = f"{year}-Q{length}"
        else:
            label = str(year)
        if label in columns:
            raise SourceSchemaError(f"VCI statement: duplicate period {label}")
        columns[label] = row
    if not columns:
        raise SourceSchemaError(f"VCI statement: no {period} periods")
    labels = sorted(columns, key=lambda x: (int(x[:4]), x), reverse=True)
    fields = [field for field in titles if any(field in columns[label] for label in labels)]
    if not fields:
        raise SourceSchemaError("VCI statement: no known fields in rows")
    out = pd.DataFrame(
        {
            "item": [titles[f]["item"] for f in fields],
            "item_en": [titles[f]["item_en"] for f in fields],
            "item_id": [snake_item_id(titles[f]["item_en"]) for f in fields],
        }
    )
    for label in labels:
        out[label] = [columns[label].get(f) for f in fields]
    return out


def price_frame(rows: list[dict[str, Any]], divisor: int = 1000) -> pd.DataFrame:
    frame = pd.DataFrame(rows).rename(columns={"t": "time", "o": "open", "h": "high", "l": "low", "c": "close", "v": "volume"})
    missing = {"time", "open", "high", "low", "close", "volume"} - set(frame.columns)
    if missing:
        raise SourceSchemaError(f"KBS price rows missing {sorted(missing)}")
    frame = frame[["time", "open", "high", "low", "close", "volume"]].copy()
    frame["time"] = pd.to_datetime(frame["time"]).dt.strftime("%Y-%m-%d %H:%M:%S")
    for column in ("open", "high", "low", "close"):
        frame[column] = pd.to_numeric(frame[column], errors="coerce") / divisor  # KBS sends VND; project uses THOUSAND VND
    frame["volume"] = pd.to_numeric(frame["volume"], errors="coerce")
    return frame.sort_values("time").reset_index(drop=True)
