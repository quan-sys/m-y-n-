"""Re-run the UNCHANGED screener on a past date and return the lists it would have shown (SPEC_KIEM_CHUNG 1B, 7)."""
from __future__ import annotations

from typing import Any

import pandas as pd

from src.screen import normalized as norm
from src.screen import pipeline
from src.screen.valuation import ManualInputs

# F-Score and Franchise never reject a bad company: they only require enough years of statements. The source
# starts in fiscal 2018, so Franchise (7 years) cannot pass before 31/3/2024. "4 cổng" drops those two checks.
HISTORY_ONLY_GATES = {"F_SCORE", "FRANCHISE"}
BASKET = "RO_THANH_KHOAN"
VARIANTS = ("V3_4_CONG", "V2_4_CONG", "V3_6_CONG", "V2_6_CONG")


def gate_sets(gates: pd.DataFrame) -> dict[str, set[str]]:
    failed = {row["ticker"]: set(norm.failed_gates(row)) for row in gates.to_dict("records")}
    return {
        "4_CONG": {t for t, f in failed.items() if not f - HISTORY_ONLY_GATES},
        "6_CONG": {t for t, f in failed.items() if not f},
    }


def run_on(source, day: str, config: dict[str, Any], log=lambda *_: None) -> pipeline.RunResult:
    # The saved annual table has no financial_income, so past dates keep the original V3 core earnings
    # (SPEC_LOI_NHUAN_LOI_TAI_CHINH 1C). The amended formula is therefore NOT tested on the past.
    fixed = {"INDUSTRY_TABLE_SCOPE": "LIQUID", "NORM_FINANCIAL_INCOME": "GIU_NGUYEN"}
    return pipeline.run(source, as_of=day, config={**config, **fixed}, manual=ManualInputs(), log=log)


def lists_on(source, day: str, config: dict[str, Any], log=lambda *_: None) -> pd.DataFrame:
    """One row per (variant, ticker) chosen on ``day``, plus the liquid basket the lists were drawn from."""
    result = run_on(source, day, config, log)
    values, gates = result.valuations, result.gates
    eligibility = [
        {"ticker": r["ticker"], "eligible": bool(r["eligibility_pass"]), "reason": str(r["eligibility_reason"])}
        for r in values.to_dict("records") if pd.notna(r.get("eligibility_pass"))
    ]
    picked: dict[str, list[str]] = {BASKET: values.loc[values.data_status.eq("OK"), "ticker"].tolist()}
    for name, passing in gate_sets(gates).items():
        v3 = pipeline._rank_v3(values, gates, passing, result.coverage.copy(), config)[0]
        v2 = pipeline._rank_v2(values, gates, passing, eligibility, result.coverage.copy(), config, day)[0]
        picked[f"V3_{name}"] = v3.ticker.tolist() if not v3.empty else []
        picked[f"V2_{name}"] = v2.ticker.tolist() if not v2.empty else []
    rows = [{"evaluation_date": day, "phien_ban": variant, "ticker": t} for variant, names in picked.items() for t in names]
    keep = ["ticker", "quarter", "price_vnd", "market_cap_vnd", "e_p", "ebit_tev", "norm_pe", "norm_status", "icb3_name", "cyclical_industry"]
    return pd.DataFrame(rows, columns=["evaluation_date", "phien_ban", "ticker"]).merge(values[keep], on="ticker", how="left")
