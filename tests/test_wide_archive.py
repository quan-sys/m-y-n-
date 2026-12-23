"""The wide archive on REAL saved tables of two tickers written back in the provider's shape (no network).

They show units, dates and the price anchor are handled; they do not prove the providers' numbers are right.
"""
import pandas as pd
import pytest

from src.kiem_chung.archive_source import FILES, ROOT, RepoArchive, to_wide
from src.kiem_chung.wide_archive import WideArchive, long_rows, period_end, read_added

DAY = "2023-09-30"


@pytest.fixture(scope="module")
def frames():
    out = {name: pd.read_csv(ROOT / path, low_memory=False) for name, path in FILES.items()}
    for name in ("raw", "adjusted", "quarterly", "annual", "events"):
        out[name] = out[name][out[name].ticker.isin(["HPG", "PHR"])].reset_index(drop=True)
    return out


@pytest.fixture(scope="module")
def folder(frames, tmp_path_factory):
    """HPG as if it had been downloaded instead of saved."""
    root = tmp_path_factory.mktemp("tai")
    (root / "px").mkdir(), (root / "st").mkdir()
    prices = frames["adjusted"].query("ticker == 'HPG'")
    prices.rename(columns={"date": "time", "close_adjusted": "close"})[["time", "close", "volume"]].to_csv(root / "px/HPG.csv", index=False)
    for name, column, period in (("quarterly", "quarter", "quarter"), ("annual", "fiscal_year", "year")):
        for statement, rows in frames[name].query("ticker == 'HPG'").groupby("statement_type"):
            wide = to_wide(rows, column)
            wide.columns = [c[:4] + "-" + c[4:] if period == "quarter" and c.startswith("20") else c for c in wide.columns]
            if period == "quarter" and statement == "BALANCE_SHEET":
                wide = pd.concat([wide, wide.iloc[:1].assign(item_id="paid_in_capital", **{"2023-Q3": 58e12, "2023-Q4": 99e12})])
            wide.to_csv(root / f"st/HPG_{statement.lower()}_{period}.csv", index=False)
    return root


def test_downloaded_statements_become_the_saved_rows(frames, folder):
    added = read_added(folder, frames)
    for name, column in (("quarterly", "quarter"), ("annual", "fiscal_year")):
        keys = ["ticker", "statement_type", "item_id", column, "period_end", "available_from"]
        saved = frames[name].query("ticker == 'HPG' and value == value")[[*keys, "value"]]
        both = saved.merge(added[name][[*keys, "value"]], on=keys, how="outer", suffixes=("", "_new"), indicator=True)
        assert both._merge.eq("both").all() and both.value.eq(both.value_new).all()


def test_empty_cells_are_dropped_not_zero():
    wide = pd.DataFrame({"item_id": ["net_sales", "other"], "2024-Q1": [None, 1.0], "2023-Q4": [5.0, 1.0]})
    rows = long_rows(wide, "AAA", "INCOME_STATEMENT", "quarter", {"net_sales"})
    assert rows[["quarter", "value", "available_from"]].values.tolist() == [["2023Q4", 5.0, "2024-01-30"]]
    assert period_end("2024") == "2024-12-31"


def test_price_is_anchored_and_shares_come_from_the_day(frames, folder):
    kept = {k: v[~v.ticker.eq("HPG")] if k in ("quarterly", "annual", "raw", "adjusted") else v for k, v in frames.items()}
    added = read_added(folder, kept)
    paid_in = added.pop("paid_in")
    joined = {**kept, **{k: pd.concat([kept[k], v], ignore_index=True) for k, v in added.items()}}
    anchors = pd.DataFrame({"ticker": ["PHR"], "day": [DAY], "date": ["2023-09-29"], "raw_close": [47.4]})
    source = WideArchive(joined, anchors, paid_in).at(DAY)
    history = source.price_history("PHR")
    assert history.time.max() <= DAY and source.last_price_vnd("PHR", history) == pytest.approx(47400)
    # The close reconstructed in the repo for that day is 74% too high; the anchor replaces it.
    assert RepoArchive(frames).at(DAY).last_price_vnd("PHR", RepoArchive(frames).at(DAY).price_history("PHR")) > 80000
    assert source.company_shares("HPG")[0] == pytest.approx(5.8e9)  # not the 2023-Q4 figure
    with pytest.raises(ValueError, match="NO_PUBLISHED_CLOSE"):
        source.last_price_vnd("HPG", source.price_history("HPG"))
