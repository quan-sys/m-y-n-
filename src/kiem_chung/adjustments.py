"""The four pre-registered changes to V3 and their pass rule (docs/SPEC_HIEU_CHINH_VIET_NAM.md, 2A and 2C).

Nothing here changes the screener: each change edits a COPY of the gate or valuation table of one past run and
calls the screener's own V3 ranking on it.
"""
from __future__ import annotations

from typing import Any, Iterable

import pandas as pd

from src.kiem_chung.replay import BASKET, gate_sets
from src.kiem_chung.tables import period
from src.screen import pipeline

BASE = "V3_GOC"
CHANGES = {
    "H1": "M-Score: loại 10% điểm cao nhất thay cho ngưỡng -1,78",
    "H2": "Rẻ: chỉ xếp hạng bằng E/P bình quân",
    "H3": "Giá: loại một phần ba số mã xa đỉnh 52 tuần nhất",
    "H4": "F-Score: loại mã từ 4 điểm trở xuống",
}
WORST_MSCORE_PCT = 0.10
FAR_FROM_HIGH_SHARE = 1 / 3
HIGH_SESSIONS, HIGH_MIN_SESSIONS = 250, 200
FSCORE_MAX_REJECTED = 4
MIN_WIN_RATE = 0.60
MIN_NAMES = 3  # a list (or half list) needs three names, so two remain after dropping the best one


def high_ratio(adjusted: pd.DataFrame, day: str) -> float | None:
    """Last close / highest close of the last 250 sessions, using sessions up to ``day`` only."""
    closes = adjusted.loc[adjusted["time"].le(day), "close"].dropna().tail(HIGH_SESSIONS)
    return None if len(closes) < HIGH_MIN_SESSIONS else float(closes.iloc[-1] / closes.max())


def far_from_high(ratios: pd.Series) -> set[str]:
    """The third furthest from its high. Names without enough sessions have no ratio and are never removed."""
    known = pd.to_numeric(ratios, errors="coerce").dropna()
    return set(known.index[known.rank(pct=True, method="first").le(FAR_FROM_HIGH_SHARE)])


def shortlist(values: pd.DataFrame, gates: pd.DataFrame, coverage: pd.DataFrame, config: dict[str, Any],
              changes: Iterable[str] = ()) -> list[str]:
    """V3 list (4 gates) with ``changes`` switched on. ``values`` carries the ``high_ratio`` column."""
    changes, values, gates = set(changes), values.copy(), gates.copy()
    if unknown := changes - set(CHANGES):
        raise ValueError(f"unknown changes: {sorted(unknown)}")
    if "H1" in changes:
        gates["m_score_flag"] = pd.to_numeric(gates["m_score"], errors="coerce").rank(pct=True).ge(1 - WORST_MSCORE_PCT)
    if "H2" in changes:
        # The V3 score averages two ranks; giving both the same column leaves the E/P rank alone.
        values["norm_ebit_tev"] = values["norm_e_p"].where(values["norm_ebit_tev"].notna())
    removed: set[str] = set()
    if "H3" in changes:
        removed |= far_from_high(values[values.data_status.eq("OK")].set_index("ticker")["high_ratio"])
    if "H4" in changes:
        removed |= set(gates.loc[pd.to_numeric(gates["fscore_total"], errors="coerce").le(FSCORE_MAX_REJECTED), "ticker"])
    # The ranking accepts any name without a failed gate, so a removed name must fail one, not only leave the set.
    gates.loc[gates.ticker.isin(removed), "snoa_status"] = "LOAI_DO_THAY_DOI"
    passing = gate_sets(gates)["4_CONG"]
    chosen = pipeline._rank_v3(values, gates, passing, coverage.copy(), config)[0]
    return [] if chosen.empty else chosen.ticker.tolist()


def trimmed_mean(returns: pd.Series) -> float | None:
    """Mean after dropping the single best name; None when the list is too short to judge."""
    returns = returns.dropna()
    return None if len(returns) < MIN_NAMES else float(returns.sort_values().iloc[:-1].mean())


def compare(rows: pd.DataFrame, universe: list[str]) -> pd.DataFrame:
    """12-month trimmed return of each changed list minus the original list, per date, for all names and each half.

    ``rows``: phien_ban, evaluation_date, ticker, return. Halves are the odd and even names of ``universe`` in
    alphabetical order. The basket cancels out of the difference, so "beats V3 against the basket" equals this.
    """
    half = {t: i % 2 for i, t in enumerate(sorted(universe))}
    rows = rows.assign(half=rows.ticker.map(half))
    out = []
    for (variant, day), g in rows[~rows.phien_ban.isin([BASE, BASKET])].groupby(["phien_ban", "evaluation_date"]):
        base = rows[rows.phien_ban.eq(BASE) & rows.evaluation_date.eq(day)]
        for label, pick in (("ca_hai", lambda d: d), ("nua_1", lambda d: d[d.half.eq(0)]), ("nua_2", lambda d: d[d.half.eq(1)])):
            a, b = pick(g), pick(base)
            new, old = trimmed_mean(a["return"]), trimmed_mean(b["return"])
            out.append({"thay_doi": variant, "evaluation_date": day, "giai_doan": period(day), "nhom_ma": label,
                        "so_ma": len(a), "so_ma_goc": len(b), "danh_sach_khac": set(a.ticker) != set(b.ticker),
                        "chenh": None if new is None or old is None else new - old})
    return pd.DataFrame(out)


def verdict(diffs: pd.DataFrame) -> pd.DataFrame:
    """Pass = better than V3 in all four cells AND on at least 60% of the dates where the lists differ."""
    out = []
    for change, g in diffs.groupby("thay_doi"):
        cells = g[g.nhom_ma.ne("ca_hai")].groupby(["giai_doan", "nhom_ma"])["chenh"].mean()
        dates = g[g.nhom_ma.eq("ca_hai") & g.danh_sach_khac & g.chenh.notna()]
        wins = dates.chenh.gt(0).mean() if len(dates) else 0.0
        ok = len(cells) == 4 and bool(cells.gt(0).all()) and wins >= MIN_WIN_RATE
        out.append({"thay_doi": change, **{f"{p} | {h}": v for (p, h), v in cells.items()},
                    "so_lan_khac": len(dates), "ty_le_thang": wins, "ket_luan": "ĐẠT" if ok else "KHÔNG ĐẠT"})
    return pd.DataFrame(out)
