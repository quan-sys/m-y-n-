"""Parser tests for src/screen/direct_client.py.

The payloads below are SYNTHETIC, written to the response shape vnstock 4.0.9 read from the same
public Vietcap/KBS endpoints (field/titleEn metrics, yearReport/lengthReport rows, KBS t/o/h/l/c/v
bars). They check the parsing only; the live check against real responses is
scripts/smoke_direct_sources.py, which compares fresh data with the saved 2026-10-29 raw files.
"""
from __future__ import annotations

import csv
from pathlib import Path

import pandas as pd
import pytest

from src.data.finance_client import normalize_financial_statement
from src.screen.direct_client import (
    SourceSchemaError,
    parse_industries,
    parse_metrics,
    price_frame,
    snake_item_id,
    statement_frame,
)

ROOT = Path(__file__).resolve().parents[1]


def test_snake_item_id_matches_every_saved_vnstock_item_id():
    """Every item_id in the saved 2026-10-29 real responses is reproduced from its English title."""
    checked = 0
    for path in (ROOT / "archive" / "runs" / "2026-10-29" / "raw").glob("*/*.csv"):
        if path.stem not in ("income_statement", "balance_sheet"):
            continue
        with path.open(encoding="utf-8") as handle:
            for row in csv.DictReader(handle):
                assert snake_item_id(row["item_en"]) == row["item_id"], (path, row["item_en"])
                checked += 1
    assert checked > 15000


METRICS = {
    "INCOME_STATEMENT": [
        {"field": "isa16", "titleEn": "Net accounting profit/(loss) before tax", "titleVi": "Tổng lợi nhuận kế toán trước thuế"},
        {"field": "isa22", "titleEn": "Attributable to parent company", "titleVi": "Lợi nhuận của Cổ đông của Công ty mẹ"},
    ],
    "BALANCE_SHEET": [{"field": "bsa2", "titleEn": "Cash and cash equivalents", "titleVi": "Tiền"}],
}


def test_statement_frame_quarters_newest_first_and_normalizes():
    titles = parse_metrics(METRICS)
    rows = [
        {"yearReport": 2026, "lengthReport": 2, "isa16": 10.0, "isa22": 7.0},
        {"yearReport": 2026, "lengthReport": 3, "isa16": 12.0, "isa22": None},
        {"yearReport": 2025, "lengthReport": 5, "isa16": 40.0, "isa22": 30.0},  # annual row inside quarters is ignored
    ]
    frame = statement_frame(rows, titles, "quarter")
    assert list(frame.columns) == ["item", "item_en", "item_id", "2026-Q3", "2026-Q2"]
    assert frame.item_id.tolist() == ["net_accounting_profit_loss_before_tax", "attributable_to_parent_company"]
    tidy = normalize_financial_statement(frame, ticker="AAA", statement_type="INCOME_STATEMENT", company_type="NON_FINANCIAL", source="t", as_of="2026-12-13")
    row = tidy[(tidy.report_period == "2026Q3") & (tidy.item_id == "attributable_to_parent_company")].iloc[0]
    assert row.data_status == "MISSING_DATA"  # a missing value stays missing, never 0


def test_statement_frame_years():
    frame = statement_frame([{"yearReport": 2025, "lengthReport": 5, "isa16": 40.0}, {"yearReport": 2024, "lengthReport": 5, "isa16": 30.0}], parse_metrics(METRICS), "year")
    assert list(frame.columns)[3:] == ["2025", "2024"]


@pytest.mark.parametrize(
    "rows",
    [[], [{"lengthReport": 1, "isa16": 1}], [{"yearReport": 2026, "lengthReport": 1, "zzz": 1}],
     [{"yearReport": 2026, "lengthReport": 1, "isa16": 1}, {"yearReport": 2026, "lengthReport": 1, "isa16": 2}]],
)
def test_statement_frame_rejects_unexpected_shapes(rows):
    with pytest.raises(SourceSchemaError):
        statement_frame(rows, parse_metrics(METRICS), "quarter")


def test_parse_industries_levels():
    frame = parse_industries([{"code": "VNM", "name": "Vinamilk", "comTypeCode": "CT", "icbLv1": {"code": "3000", "name": "Hàng Tiêu dùng"}, "icbLv2": {"code": "3500", "name": "Thực phẩm và đồ uống"}}])
    assert frame.icb_level.tolist() == [1, 2] and frame.loc[1, "icb_name"] == "Thực phẩm và đồ uống"
    with pytest.raises(SourceSchemaError):
        parse_industries([{"code": "X"}])


def test_price_frame_converts_vnd_to_thousand_vnd():
    frame = price_frame([{"t": "2026-10-29 07:00", "o": 17150, "h": 17200, "l": 16000, "c": 16050, "v": 11909200}])
    assert frame.loc[0, "close"] == pytest.approx(16.05)  # matches the saved PNJ row (thousand VND)
    with pytest.raises(SourceSchemaError):
        price_frame([{"t": "2026-10-29", "c": 1}])
