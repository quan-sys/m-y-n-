"""Offline synthetic cases plus the dated HNX cohort from the saved 24/12/2026 listing."""
from __future__ import annotations

import json

import pandas as pd
import pytest

from scripts import screen
from src.screen.config import load_screen_config
from src.screen.direct_client import DirectClient, SourceSchemaError
from src.screen.source_checks import TRANSFER_FILE, check_interest_sample, check_listing, interest_frame
from src.screen.sources import LiveSource


def _income(label="in_which_interest_expenses", value=-150):
    return pd.DataFrame([{"item": "Lãi", "item_en": "In which: interest expenses", "item_id": label, "2025": value}])


@pytest.mark.parametrize("title", ["Interest expenses", "In which: interest expenses"])
@pytest.mark.parametrize("period,length", [("quarter", 2), ("year", 5)])
def test_only_verified_titles_normalize_directly(title, period, length):
    class Client(DirectClient):
        def _vci_handshake(self):
            pass

        def get_json(self, url, *args, **kwargs):
            if url.endswith("/metrics"):
                return {"data": {"INCOME_STATEMENT": [{"field": "isa8", "titleEn": title}]}}
            return {"data": {period + "s": [{"yearReport": 2025, "lengthReport": length, "isa8": -123}]}}

    client = Client()
    result = client.statement("ABC", "income_statement", period)
    assert result.item_id.tolist() == ["interest_expenses"] and result.item_en.tolist() == [title]
    assert result.iloc[0, -1] == -123
    client._metrics["ABC"]["isa8"]["item_en"] = "Unknown metric"
    with pytest.raises(SourceSchemaError, match="ABC.*isa8"):
        client.statement("ABC", "income_statement", period)


def test_duplicate_and_conflicting_interest():
    original = pd.concat([_income(), _income("interest_expenses")], ignore_index=True)
    assert len(interest_frame(original, "ABC")) == 1
    assert len(original) == 2 and original.item_id.iloc[0] == "in_which_interest_expenses"
    for value in (0, 150, None):
        frame = pd.concat([_income(), _income("interest_expenses", value)], ignore_index=True)
        with pytest.raises(ValueError, match="ABC 2025: CONFLICTING"):
            interest_frame(frame, "ABC")


def test_real_zero_missing_row_and_null_are_distinct():
    check_interest_sample(interest_frame(_income(value=0), "ABC"), "ABC", "2025")
    for frame in [_income("another_item"), _income(value=None)]:
        with pytest.raises(ValueError, match="ABC 2025"):
            check_interest_sample(interest_frame(frame, "ABC"), "ABC", "2025")


@pytest.mark.parametrize("period,key,column,last", [
    ("year", "annual_income_statement", "2025", "2025"),
    ("quarter", "income_statement", "2026-Q3", "2026Q3"),
])
def test_cached_alias_does_not_modify_file(tmp_path, period, key, column, last):
    source = LiveSource(cache_dir=tmp_path, as_of="2026-12-31", config=load_screen_config())
    path, meta = source._paths("ABC", key)
    path.parent.mkdir(parents=True)
    _income().rename(columns={"2025": column}).to_csv(path, index=False)
    meta.write_text(json.dumps({"latest_period": last, "fetched_on": "2026-12-31"}))
    original = path.read_bytes()
    source.client = None  # accidental network attempts cannot leave this test
    result = source._statement("ABC", "income_statement", period)
    check_interest_sample(result, "ABC", column)
    assert result[column].iat[0] == -150
    assert path.read_bytes() == original


def test_bad_control_stops_before_run_and_ledger(tmp_path, monkeypatch):
    monkeypatch.setattr(screen.so, "today_vn", lambda: "2027-02-15")
    monkeypatch.setattr(DirectClient, "statement", lambda *args: _income("unknown"))
    monkeypatch.setattr(screen, "run", lambda *args, **kwargs: pytest.fail("must stop before running"))
    assert screen.main(["--so-dir", str(tmp_path)]) == 2
    assert not list(tmp_path.iterdir())


def _listing():
    symbols = TRANSFER_FILE.read_text().splitlines()
    stocks = [(t, "HNX", "stock") for t in symbols]
    stocks += [(f"{s}{i}", s, "stock") for s in ("UPCOM", "HOSE") for i in range(205)]
    return pd.DataFrame(stocks + [(symbols[0], "HNX", "fund")], columns=["symbol", "exchange", "type"])


def test_exchange_rule_dated_and_stock_only():
    frame = _listing()
    assert check_listing(frame, "2026-12-25")["HNX"] == 299
    frame.loc[frame.type.eq("stock") & frame.exchange.eq("HNX"), "exchange"] = "HOSE"
    assert "HNX" not in check_listing(frame, "2026-12-28")
    with pytest.raises(ValueError, match="HNX"):
        check_listing(frame, "2026-12-23")
    for invalid, reason in [(frame.iloc[1:], "missing="), (pd.concat([frame, frame.iloc[:1]]), "duplicate="),
                            (_listing(), "not_HOSE=")]:
        with pytest.raises(ValueError, match=reason + ".*" + frame.symbol.iat[0]):
            check_listing(invalid, "2026-12-28")


def test_invalid_live_listing_is_never_cached(tmp_path):
    source = LiveSource(cache_dir=tmp_path, as_of="2026-12-31", config=load_screen_config())
    source.client = type("Partial", (), {"listing": staticmethod(_listing)})()
    with pytest.raises(ValueError, match="not_HOSE"):
        source.listing()
    assert not list(tmp_path.rglob("listing.csv"))
