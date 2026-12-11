# Sprint 9-6 — Diagnostic Walk-Forward Ablation (Step 1 + F-Score without 5-year Franchise)

Status: **OWNER-APPROVED DIAGNOSTIC EXPERIMENT (`2026-12-11`).**

## 1. Scope
- Isolate the 5-year annual-history bottleneck of Franchise Power (`PROPOSED_FRANCHISE_MIN_YEARS = 5`), which left `VALUE_PLUS_GATES` with 0 passing tickers from 2019 through 2023 (`n_periods = 7` / `3`, `SAMPLE_TOO_SMALL_FOR_INFERENCE`).
- Evaluate a 5-gate ablation configuration (`VALUE_PLUS_STEP1_AND_FSCORE`: clears `high_accrual_flag`, `m_score_flag`, `distress_high_risk`, and has computable `fscore_status == "OK"`, without requiring 5-year Franchise Power) alongside `VALUE_ONLY` on the committed Sprint 9-3/9-4A/9-4C/9-5B inputs.
- Strictly diagnostic (`diagnostic_only = True`, `Known biases` mandatory, no live API calls, no winner declaration, no production config change).

## 2. Data Rules
- Reuse committed local inputs only: `data/screener/candidates_pit/2026-07-26/value_candidates_point_in_time.csv.gz`, `data/screener/gates_pit/2026-07-27/gate_values_point_in_time.csv.gz`, `data/price_history/2026-07-22/daily_close.csv.gz`, `data/price_history/2026-07-28/benchmark_daily_close.csv.gz`.
- Reuse `src/backtest/eligibility.py`, `src/backtest/engine.py`, `src/backtest/metrics.py`, `src/backtest/window.py` and `config/screener.yaml` verbatim.
- Record `n_periods` on every metrics row and flag `SAMPLE_TOO_SMALL_FOR_INFERENCE` whenever `n_periods < 12`.

## 3. Required Output Schema
- `data/backtest/walk_forward_ablation/ablation_metrics_summary.csv`
- `docs/REPORT_WALK_FORWARD_ABLATION.md` (with mandatory `Known biases` section).

## 4. Must NOT Include
- Any live API call, any change to `config/screener.yaml` thresholds, any expected-return claim, or any recommendation to enable/disable gates in production without further forward-test evidence.
