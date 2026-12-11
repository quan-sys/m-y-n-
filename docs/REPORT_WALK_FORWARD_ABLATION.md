# Sprint 9-6 — Diagnostic Walk-Forward Ablation Report (Step 1 + F-Score without 5y Franchise)

> **DIAGNOSTIC ONLY (`diagnostic_only=True`).** Not expected return, not investment advice.

## Known biases

- The universe contains only companies listed today, so companies delisted before today are absent and those are disproportionately the worst performers.
- All fundamentals from Sprint 3-7 are restated data and are not point-in-time.
- Results are usable only for RELATIVE comparison between configurations sharing the same bias, never as an expected return.

## Ablation Summary (`VALUE_ONLY` vs `VALUE_PLUS_STEP1_AND_FSCORE`)

| config_id | start_date | end_date | n_periods | sample_flag | CAGR | Vol | Sharpe | MaxDD |
|---|---|---|---:|---|---:|---:|---:|---:|
| ALL__ebit_tev__VALUE_ONLY | 2019-04-01 | 2025-12-31 | 27 | OK_FOR_DIAGNOSTIC | 14.87% | 36.20% | 0.568 | -56.15% |
| ALL__ebit_tev__VALUE_PLUS_STEP1_AND_FSCORE | 2021-03-31 | 2025-12-31 | 19 | OK_FOR_DIAGNOSTIC | 11.72% | 27.26% | 0.547 | -47.56% |
| ALL__e_p__VALUE_ONLY | 2019-04-01 | 2025-12-31 | 27 | OK_FOR_DIAGNOSTIC | 13.70% | 38.95% | 0.530 | -57.73% |
| ALL__e_p__VALUE_PLUS_STEP1_AND_FSCORE | 2021-03-31 | 2025-12-31 | 19 | OK_FOR_DIAGNOSTIC | 6.61% | 27.67% | 0.375 | -50.96% |
| PRICE_OK__ebit_tev__VALUE_ONLY | 2019-04-01 | 2025-12-31 | 27 | OK_FOR_DIAGNOSTIC | 12.76% | 30.23% | 0.552 | -47.48% |
| PRICE_OK__ebit_tev__VALUE_PLUS_STEP1_AND_FSCORE | 2021-03-31 | 2025-12-31 | 19 | OK_FOR_DIAGNOSTIC | 11.51% | 25.07% | 0.561 | -44.78% |
| PRICE_OK__e_p__VALUE_ONLY | 2019-04-01 | 2025-12-31 | 27 | OK_FOR_DIAGNOSTIC | 15.29% | 35.38% | 0.581 | -51.44% |
| PRICE_OK__e_p__VALUE_PLUS_STEP1_AND_FSCORE | 2021-03-31 | 2025-12-31 | 19 | OK_FOR_DIAGNOSTIC | 11.55% | 27.82% | 0.533 | -46.55% |
