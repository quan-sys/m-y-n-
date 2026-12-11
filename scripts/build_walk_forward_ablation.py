"""Diagnostic walk-forward ablation: Step 1 Cleaning + F-Score (excluding 5y Franchise)."""

from __future__ import annotations

from pathlib import Path
import sys
from typing import Any

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

MIN_INFERENCE_PERIODS = 12
SAMPLE_TOO_SMALL_FLAG = "SAMPLE_TOO_SMALL_FOR_INFERENCE"
MAX_EXECUTION_SESSION_ADVANCES = 8
from src.backtest.eligibility import compute_eligibility
from src.backtest.engine import KNOWN_BIASES, load_engine_config, run_engine
from src.backtest.metrics import metrics_from_value_series
from src.common.config import DEFAULT_CONFIG_PATH, load_screener_config
from src.common.io import configure_utf8_console


def _build_session_index(prices: pd.DataFrame) -> tuple[list[str], dict[str, set[str]]]:
    valid = prices[
        pd.to_numeric(prices["close_adjusted"], errors="coerce").gt(0)
        & pd.to_numeric(prices["volume"], errors="coerce").gt(0)
    ]
    traded_by_date: dict[str, set[str]] = {}
    for dt, grp in valid.groupby("date", sort=True):
        traded_by_date[str(dt)] = set(grp["ticker"].astype(str).str.upper())
    return sorted(traded_by_date), traded_by_date


def _resolve_execution_date(
    eval_date: str,
    carried: set[str],
    sessions: list[str],
    traded_by_date: dict[str, set[str]],
) -> str:
    idx = 0
    while idx < len(sessions) and sessions[idx] < eval_date:
        idx += 1
    if idx >= len(sessions):
        raise RuntimeError(f"No market session on or after {eval_date}")
    for offset in range(MAX_EXECUTION_SESSION_ADVANCES + 1):
        if idx + offset >= len(sessions):
            break
        candidate_date = sessions[idx + offset]
        if carried.issubset(traded_by_date.get(candidate_date, set())):
            return candidate_date
    return sessions[idx]

CANDIDATES_PATH = ROOT / "data" / "screener" / "candidates_pit" / "2026-07-26" / "value_candidates_point_in_time.csv.gz"
GATES_PATH = ROOT / "data" / "screener" / "gates_pit" / "2026-07-27" / "gate_values_point_in_time.csv.gz"
PRICES_PATH = ROOT / "data" / "price_history" / "2026-07-22" / "daily_close.csv.gz"
OUTPUT_CSV = ROOT / "data" / "backtest" / "walk_forward_ablation" / "ablation_metrics_summary.csv"
REPORT_MD = ROOT / "docs" / "REPORT_WALK_FORWARD_ABLATION.md"
HOLDING_COUNT = 20


def passes_step1_and_fscore(gate_row: pd.Series) -> bool:
    """Return True if a ticker clears Step 1 exclusion gates and has computable F-Score (no 5y Franchise)."""
    def _is_false(val: Any) -> bool:
        return str(val).strip().lower() == "false"

    return (
        _is_false(gate_row.get("high_accrual_flag"))
        and _is_false(gate_row.get("m_score_flag"))
        and _is_false(gate_row.get("distress_high_risk"))
        and str(gate_row.get("fscore_status", "")).strip().upper() == "SCORED"
    )


def build_ablation_targets(
    candidates: pd.DataFrame,
    gates: pd.DataFrame,
    prices: pd.DataFrame,
    *,
    population: str = "ALL",
    metric: str = "ebit_tev",
    gate_mode: str = "VALUE_PLUS_STEP1_AND_FSCORE",
    min_sessions: int = 200,
    gap_days: int = 180,
) -> tuple[dict[str, dict[str, float]], dict[str, pd.DataFrame], dict[str, int]]:
    """Build PIT rebalance targets and eligibility frames for a single ablation configuration."""
    subset = candidates[
        (candidates["population_id"] == population)
        & (candidates["metric"] == metric)
        & (candidates["in_cheap_set"].astype(str).str.lower() == "true")
    ].copy()
    gates_wf = gates[gates["grid_role"] == "WALK_FORWARD"].copy()
    gate_pass_by_date: dict[str, set[str]] = {}
    if gate_mode == "VALUE_PLUS_STEP1_AND_FSCORE":
        pass_mask = gates_wf.apply(passes_step1_and_fscore, axis=1)
        for eval_date, grp in gates_wf[pass_mask].groupby("evaluation_date"):
            gate_pass_by_date[str(eval_date)] = set(grp["ticker"].astype(str).str.upper())

    eval_dates = sorted(subset["evaluation_date"].astype(str).unique())
    targets_by_date: dict[str, dict[str, float]] = {}
    eligibility_by_date: dict[str, pd.DataFrame] = {}
    pool_sizes: dict[str, int] = {}

    for eval_date in eval_dates:
        elig = compute_eligibility(
            prices[prices["date"] < eval_date],
            eval_date,
            min_traded_sessions_12m=min_sessions,
            ticker_identity_gap_days=gap_days,
        )
        eligible_tickers = set(elig.loc[elig["eligible"], "ticker"].astype(str).str.upper())
        date_cands = subset[subset["evaluation_date"].astype(str) == eval_date].copy()
        date_cands["ticker"] = date_cands["ticker"].astype(str).str.upper()
        date_cands = date_cands[date_cands["ticker"].isin(eligible_tickers)]
        if gate_mode == "VALUE_PLUS_STEP1_AND_FSCORE":
            allowed = gate_pass_by_date.get(eval_date, set())
            date_cands = date_cands[date_cands["ticker"].isin(allowed)]
        date_cands["rank_num"] = pd.to_numeric(date_cands["rank_in_population"], errors="coerce")
        date_cands = date_cands.sort_values(["rank_num", "ticker"], ascending=[True, True])
        pool_sizes[eval_date] = len(date_cands)
        selected = date_cands.head(HOLDING_COUNT)["ticker"].tolist()
        weight = 1.0 / len(selected) if selected else 0.0
        targets_by_date[eval_date] = {ticker: weight for ticker in selected}
        eligibility_by_date[eval_date] = elig
    return targets_by_date, eligibility_by_date, pool_sizes


def run_ablation() -> pd.DataFrame:
    config_raw = load_screener_config(DEFAULT_CONFIG_PATH)
    engine_config = load_engine_config(DEFAULT_CONFIG_PATH)
    initial_capital = float(config_raw["PORTFOLIO_CAPITAL_VND"])
    min_sessions = int(config_raw["MIN_TRADED_SESSIONS_12M"])
    gap_days = int(config_raw["TICKER_IDENTITY_GAP_DAYS"])

    candidates = pd.read_csv(CANDIDATES_PATH)
    gates = pd.read_csv(GATES_PATH)
    prices = pd.read_csv(PRICES_PATH, usecols=["ticker", "date", "close_adjusted", "volume"])
    prices["ticker"] = prices["ticker"].astype(str).str.strip().str.upper()
    sessions, traded_by_date = _build_session_index(prices)

    rows: list[dict[str, Any]] = []
    for population in ("ALL", "PRICE_OK"):
        for metric in ("ebit_tev", "e_p"):
            for gate_mode in ("VALUE_ONLY", "VALUE_PLUS_STEP1_AND_FSCORE"):
                config_id = f"{population}__{metric}__{gate_mode}"
                targets_nom, elig_nom, pools_nom = build_ablation_targets(
                    candidates,
                    gates,
                    prices,
                    population=population,
                    metric=metric,
                    gate_mode=gate_mode,
                    min_sessions=min_sessions,
                    gap_days=gap_days,
                )
                active_dates = [d for d in sorted(targets_nom) if targets_nom[d]]
                if len(active_dates) < 2:
                    continue
                exec_targets: dict[str, dict[str, float]] = {}
                exec_elig: dict[str, pd.DataFrame] = {}
                exec_pools: dict[str, int] = {}
                carried: set[str] = set()
                for eval_date in active_dates:
                    exec_date = _resolve_execution_date(eval_date, carried, sessions, traded_by_date)
                    exec_targets[exec_date] = targets_nom[eval_date]
                    exec_elig[exec_date] = elig_nom[eval_date]
                    exec_pools[exec_date] = pools_nom[eval_date]
                    carried = set(targets_nom[eval_date])

                result = run_engine(
                    prices,
                    exec_targets,
                    exec_elig,
                    config=engine_config,
                    initial_value=initial_capital,
                    candidate_pool_sizes_by_rebalance=exec_pools,
                    portfolio_size=HOLDING_COUNT,
                )
                vs = result.value_series.copy()
                vs_valid = vs[pd.to_numeric(vs["portfolio_value"], errors="coerce").notna()].copy()
                if len(vs_valid) < 2:
                    continue
                date_col = "date" if "date" in vs_valid.columns else "rebalance_date"
                metrics = metrics_from_value_series(
                    vs_valid.rename(columns={"rebalance_date": "date"}),
                    periods_per_year=4,
                    rf_annual=0.0,
                )
                n_periods = int(metrics.n_periods)
                rows.append(
                    {
                        "config_id": config_id,
                        "population": population,
                        "metric": metric,
                        "gate_mode": gate_mode,
                        "start_date": str(vs_valid[date_col].iloc[0]),
                        "end_date": str(vs_valid[date_col].iloc[-1]),
                        "n_periods": n_periods,
                        "sample_flag": SAMPLE_TOO_SMALL_FLAG if n_periods < MIN_INFERENCE_PERIODS else "OK_FOR_DIAGNOSTIC",
                        "diagnostic_only": True,
                        "cagr": metrics.cagr,
                        "annualized_volatility": metrics.annualised_volatility,
                        "sharpe": metrics.sharpe,
                        "sortino": metrics.sortino,
                        "max_drawdown": metrics.max_drawdown,
                        "total_costs_vnd": float(pd.to_numeric(result.trade_log["cost_paid"], errors="coerce").sum()) if not result.trade_log.empty else 0.0,
                        "source": "data/screener/candidates_pit+gates_pit+daily_close",
                        "as_of": "2026-07-28",
                        "data_status": "OK",
                    }
                )
    return pd.DataFrame(rows)


def render_report(summary: pd.DataFrame) -> str:
    lines = [
        "# Sprint 9-6 — Diagnostic Walk-Forward Ablation Report (Step 1 + F-Score without 5y Franchise)",
        "",
        "> **DIAGNOSTIC ONLY (`diagnostic_only=True`).** Not expected return, not investment advice.",
        "",
        "## Known biases",
        "",
    ]
    for bias in KNOWN_BIASES:
        lines.append(f"- {bias}")
    lines.extend(
        [
            "",
            "## Ablation Summary (`VALUE_ONLY` vs `VALUE_PLUS_STEP1_AND_FSCORE`)",
            "",
            "| config_id | start_date | end_date | n_periods | sample_flag | CAGR | Vol | Sharpe | MaxDD |",
            "|---|---|---|---:|---|---:|---:|---:|---:|",
        ]
    )
    for row in summary.to_dict("records"):
        cagr_s = f"{row['cagr'] * 100:.2f}%" if pd.notna(row["cagr"]) else "N/A"
        vol_s = f"{row['annualized_volatility'] * 100:.2f}%" if pd.notna(row["annualized_volatility"]) else "N/A"
        sh_s = f"{row['sharpe']:.3f}" if pd.notna(row["sharpe"]) else "N/A"
        dd_s = f"{row['max_drawdown'] * 100:.2f}%" if pd.notna(row["max_drawdown"]) else "N/A"
        lines.append(
            f"| {row['config_id']} | {row['start_date']} | {row['end_date']} | {row['n_periods']} | "
            f"{row['sample_flag']} | {cagr_s} | {vol_s} | {sh_s} | {dd_s} |"
        )
    return "\n".join(lines) + "\n"


def main() -> int:
    configure_utf8_console()
    summary = run_ablation()
    OUTPUT_CSV.parent.mkdir(parents=True, exist_ok=True)
    summary.to_csv(OUTPUT_CSV, index=False, lineterminator="\n")
    REPORT_MD.write_text(render_report(summary), encoding="utf-8", newline="\n")
    print(f"ablation_rows={len(summary)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
