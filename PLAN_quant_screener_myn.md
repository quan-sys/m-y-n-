# PLAN_quant_screener_myn.md — Master Plan (Reconstructed from Canonical GitHub Artifacts)

> **Provenance & Reconstruction Notice (`2026-12-11`):**
> The original `PLAN_quant_screener_myn.md` referenced by `AGENTS.md` was lost prior to this audit. This replacement document was reconstructed **strictly from verified artifacts on `quan-sys/m-y-n-` (`main` @ `1d9a35fabbd72e17a54039e7f0e45aa64617a1f4`)**: `AGENTS.md`, `CHANGELOG.md`, `data_contract.md`, `config/screener.yaml`, `docs/SPEC_SPRINT_*.md`, `docs/SPEC_FORWARD_TEST.md`, `docs/SPEC_BENCHMARK_COMPARISON.md`, and `docs/KNOWN_LIMITS_AND_DEFERRED_DEFECTS.md`.
> Nothing here was fabricated from memory. Every fact carries an explicit uncertainty label per `AGENTS.md` §9: `✅ verified` / `⚠️ estimate or secondary source` / `❓ unverified`.

---

## 1. Mission, Scope & Hard Boundaries

- **Purpose (`✅ verified`, `AGENTS.md` §1):** Build a reproducible, point-in-time (PIT) Quantitative Value stock screener and research pipeline for Vietnamese equities (`clean → value → quality → signals → portfolio → walk-forward / forward test`) on top of the M0 universe builder and Sprint 2.x weekly sector-cycle monitor.
- **Research & Education Only (`✅ verified`, `AGENTS.md` §8):** No live trading, no order placement, no shorting logic anywhere (long-only). Screener outputs are research starting points, never buy/sell recommendations.
- **Workflow (`✅ verified`, `AGENTS.md` §2):** Spec first (`docs/SPEC_SPRINT_N.md`), owner approval before code, implement only in-scope items, respect "Must NOT Include" as a hard boundary.
- **Data Integrity (`✅ verified`, `AGENTS.md` §3):**
  1. Never fabricate financial data, prices, share counts, or missing values. Missing data stays missing (`MISSING_DATA` / `UNSCORED` / empty), never silently filled with `0`.
  2. Every output row carries `source`, `as_of` (or `evaluation_date` where spec-defined), and `data_status`; rejected rows carry a non-empty `reject_reason`.
  3. Unit tests use local fixtures only and never call live APIs; live smoke tests run separately.
  4. Point-in-time discipline: every financial statement consumption enforces `available_from <= evaluation_date`.

---

## 2. TRẠNG THÁI XÁC MINH (Verified Constants & Market Rules)

| Constant / Rule | Value | Status & Primary Source |
|---|---|---|
| Publication lags (Circular 96/2020/TT-BTC, Art. 10 & 14) | `LAG_QUARTER = 30`, `LAG_SEMIANNUAL = 60`, `LAG_ANNUAL = 90` days | `✅ verified` (`AGENTS.md` §4, `src/data/finance_client.py`) |
| Financial statement format & join key | LONG format (`item`, `item_en`, `item_id`, period cols); join strictly on `item_id` | `✅ verified` (`data_contract.md`, `src/data/finance_client.py`) |
| Publication date field in `vnstock` statements | Absent; must use verified publication date or `period_end + LAG` | `✅ verified` (`AGENTS.md` §4) |
| `vnstock` `ratio` endpoint | **BANNED** (corrupted period headers) | `✅ verified` (`AGENTS.md` §4, `data_contract.md`) |
| Legacy `Vnstock()` entry class | **BANNED** (deprecated 2025-08-31); use `vnstock.api` | `✅ verified` (`AGENTS.md` §4) |
| Units contract (VND vs thousand VND) | Statements = raw VND; VCI/KBS historical OHLC = thousand VND (`×1000` exactly once when combining with fundamentals); KBS board `close_price` = raw VND | `✅ verified` (`AGENTS.md` §4, `SPEC_SPRINT_5.md`, `data_contract.md`) |
| Financial-sector statements | Distinct schema (e.g. VCB 86 BS rows vs 122 non-financial); excluded in Screener v1 (`FINANCIAL_SECTOR_EXCLUDED`), never force-normalized | `✅ verified` (`AGENTS.md` §4, §6) |
| UPCoM exclusion in v1 | Excluded in Screener v1 (`UPCOM_EXCLUDED_V1`) | `✅ verified` (`AGENTS.md` §6) |
| Momentum veto | **OFF by default** (VN empirical evidence not significant; Huang/Liu/Shu 2023). Do not enable without walk-forward evidence. | `✅ verified` (`AGENTS.md` §6) |
| Transaction costs & settlement (backtest) | Brokerage `0.3%` per side, sell tax `0.1%`, settlement `T+2` (`BDay(2)`) | `⚠️ estimate or secondary source` (`config/screener.yaml`, `CHANGELOG.md` 2026-07-22; owner-supplied estimates, sell tax `0.1%` aligns with VN listed-share tax, brokerage fee unverified against a specific broker schedule) |

---

## 3. Configuration Parameters (`config/screener.yaml`)

All tunable thresholds live in `config/screener.yaml` (hard-coding thresholds in source code is a defect per `AGENTS.md` §5). Changes require owner approval and a `CHANGELOG.md` reason.

- **Sprint 3 duplicate `item_id` resolution (`✅ verified`):** `IDENTITY_TOL: 0.01`, `IDENTITY_MIN_PERIODS: 3`, `IDENTITY_MARGIN: 5.0`, `DUP_MATERIALITY_EPS: 0.01`.
- **Sprint 4 Step 1 cleaning (`✅ verified`):** `ACCRUAL_WORST_PCT: 0.10` (US hypothesis; log VN percentiles), `MSCORE_THRESHOLD: -1.78` (US hypothesis; log VN percentiles), `DISTRESS_REQUIRE_HOSE_WARNING: false` (used by Sprint 9-4C where historical HoSE warnings are absent; Step 1 production defaults to 3-signal), `SECTOR_MODE: whole_universe_log`, `SECTOR_REJECT_RATIO_REVIEW_THRESHOLD: 2.0` (Sprint 8D-3).
- **Blocked parameter (`✅ verified`, `DEF-4`):** `NET_DEBT_EBITDA_CAP` is **explicitly absent** and locked by `tests/test_repo_decision_guards.py` until owner-approved.
- **Sprint 5 Value (`✅ verified`):** `VALUE_CHEAPEST_PCT: 0.30`, `TEV_MIN_FRACTION_OF_MARKET_CAP: 0.20` (diagnostic-only per `DEF-1`).
- **Sprint 6 / 8D Quality (`✅ verified`):** `CRITERION_7_MATERIALITY_PCT: 0.01` (owner-approved 2026-08-01, applied to both par-capital increase and cash proceeds under one key).
- **Sprint 7 Portfolio (`✅ verified`):** `LIQUIDITY_ADTV_DAYS: 5`, `PORTFOLIO_CAPITAL_VND: 1000000000` (research model parameter, not personal capital confirmation).
- **Sprint 8 Backtest & Window (`✅ verified`):** `MIN_TRADED_SESSIONS_12M: 200`, `TICKER_IDENTITY_GAP_DAYS: 180` (`DEF-2`), `BROKERAGE_FEE_PCT_PER_SIDE: 0.003`, `SELL_TAX_PCT: 0.001`, `SETTLEMENT_LAG_DAYS: 2`, `MIN_CANDIDATE_POOL_MULTIPLE: 1.5`, `SELECTION_RATIO_REPORT_THRESHOLD: 0.70`.

---

## 4. Binding Screener Formulas (Verbatim from Approved Sprint Specs)

### Step 1 — Cleaning (`docs/SPEC_SPRINT_4.md`, `✅ verified`)
Fixed rejection order: (1) `FINANCIAL_SECTOR_EXCLUDED` → (2) `UPCOM_EXCLUDED_V1` → (3) `HIGH_ACCRUAL` → (4) `M_SCORE_FLAG` → (5) `PFD_HIGH_RISK`.
- **STA (Sloan Scaled Total Accruals):**
  `STA = (ΔCA - ΔCash - (ΔCL - ΔSTD - ΔTaxPayable) - D&A) / avg(TA_N, TA_{N-1})`
- **SNOA (VAS-adjusted Scaled Net Operating Assets):**
  `OpAssets = TA - (Cash + ST_Inv)`; `OpLiab = TA - (ST_Debt + LT_Debt + Equity)`; `SNOA = (OpAssets - OpLiab) / TA_{N-1}` (excludes `minority_interests` and `preferred_shares`).
- **HIGH_ACCRUAL Rule:** UNION of worst `ACCRUAL_WORST_PCT` (10%) STA and worst 10% SNOA across the non-financial HOSE/HNX universe.
- **Beneish M-Score:**
  `M = -4.840 + 0.920*DSRI + 0.528*GMI + 0.404*AQI + 0.892*SGI + 0.115*DEPI - 0.172*SGAI + 4.679*TATA - 0.327*LVGI`, flagged when `M > MSCORE_THRESHOLD` (`-1.78`).
- **Simple Distress (`PFD_HIGH_RISK`):** 3 threshold-free signals in production (`undistributed_earnings_N < 0`, `owners_equity_N < 0`, or active exchange special monitoring / warning list per `LIM-1`). `NET_DEBT_EBITDA_CAP` remains blocked (`DEF-4`).

### Step 2 — Value (`docs/SPEC_SPRINT_5.md`, `✅ verified`)
Two independent yield metrics (higher = cheaper), never blended into a single score; cheapest `VALUE_CHEAPEST_PCT` (30%) enters each candidate list:
- **`EBIT_PROXY_VAS`:** `TTM(net_accounting_profit_loss_before_tax) + TTM(interest_term)` where `interest_term = abs(interest_expenses)` by default, or `-abs(interest_expenses)` for verified interest-waiver/credit overrides in `manual_inputs/interest_sign_overrides.csv`. Always labelled `EBIT_PROXY_VAS`, never IFRS EBIT.
- **`TEV`:** `market_cap_vnd + short_term_borrowings + long_term_borrowings - cash_and_cash_equivalents + (minority_interests if explicit else omitted)`. Never subtract `short_term_investments`; never use `total_liabilities` as debt.
- **`E/P`:** `TTM(attributable_to_parent_company) / market_cap_vnd`.
- Exclusions: `ebit < 0`, `tev <= 0`, `earnings < 0`.

### Step 3 — Quality (`docs/SPEC_SPRINT_6.md` & `docs/SPEC_SPRINT_8D.md`, `✅ verified`)
- **Piotroski F-Score (9 binary criteria, 0–9, explicit `UNSCORED`):**
  1. `ROA_N > 0` (`consolidated net_profit_loss_after_tax / TA_{N-1}`)
  2. `CFO_N / TA_{N-1} > 0`
  3. `ROA_N > ROA_{N-1}`
  4. `CFO_N / TA_{N-1} > ROA_N`
  5. `LT_Debt_N / avg(TA_N, TA_{N-1}) < LT_Debt_{N-1} / avg(TA_{N-1}, TA_{N-2})`
  6. `(CA_N / CL_N) > (CA_{N-1} / CL_{N-1})`
  7. **No material share issuance (`SPEC_SPRINT_8D` §4.2):** `material_share_increase = (common_shares_N - common_shares_{N-1}) / common_shares_{N-1} > CRITERION_7_MATERIALITY_PCT`; `material_issue_proceeds = proceeds_from_issue_of_shares_N / common_shares_N > CRITERION_7_MATERIALITY_PCT`. Four settled branches unchanged; `material_share_increase and not material_issue_proceeds` → `UNSCORED` (`SHARE_INCREASE_NO_CASH_SUSPECTED`).
  8. `gross_margin_N > gross_margin_{N-1}` (non-positive `net_sales` → `UNSCORED`)
  9. `asset_turnover_N > asset_turnover_{N-1}` (`net_sales_N / TA_{N-1} > net_sales_{N-1} / TA_{N-2}`); non-positive `net_sales_N` or `net_sales_{N-1}` → `UNSCORED` (`SPEC_SPRINT_8D` §3).
  - Ranking ratio = `F_SCORE_POINTS / F_SCORE_CRITERIA_SCORED` with `MIN_SCORED_CRITERIA = 7` (`LOW_CONFIDENCE_SCORED_DENOMINATOR` below 7).
- **Franchise Power:** Equal-weight mean of long-term arithmetic mean `ROC_t = EBIT_PROXY_VAS_t / avg(IC_t, IC_{t-1})` (`IC = owners_equity + short_term_borrowings + long_term_borrowings - cash_and_cash_equivalents`) and `margin_stability = mean(gross_margin) / pstdev(gross_margin)`. Minimum history: `PROPOSED_FRANCHISE_MIN_YEARS = 5` (flags `INSUFFICIENT_HISTORY` below 5).
- **Composite Quality:** Mean of available component percentiles (`[0, 1]`), ranked independently inside `EBIT/TEV` and `E/P` candidate lists.

### Step 4 — Portfolio & Cadence (`docs/SPEC_SPRINT_7.md`, `✅ verified`)
- Separate `EBIT/TEV` and `E/P` portfolios (no blending, no winner declaration).
- Equal-weight target of 20 holdings (`HOLDING_COUNT = 20`), max ICB2 sector weight `25%` (`SECTOR_CAP = 0.25`), liquidity screen via `LIQUIDITY_ADTV_DAYS = 5`.
- Quarterly rebalance cadence: final exchange trading day of March, June, September, December.

---

## 5. Sprint Roadmap & Completion Status

| Sprint | Scope | Status (`✅ verified`) |
|---|---|---|
| **M0 & Sprint 2.x** | Universe builder, ICB2 weekly sector-cycle report, AI handoff & driver archive | Completed |
| **Sprint 3** | PIT financial statements (`FinanceClient`), duplicate `item_id` resolution, snapshots | Completed (97.78% coverage on 315 non-financials) |
| **Sprint 4** | Step 1 cleaning (STA, SNOA, M-Score, Distress, HoSE/HNX warning gate) | Completed (153 survivors as of `2026-07-18`) |
| **Sprint 5** | Step 2 valuation (`EBIT/TEV`, `E/P`, calibrated KBS market cap) | Completed |
| **Sprint 6** | Step 3 quality (Piotroski F-Score, Franchise Power, composite quality) | Completed (pre-8D) |
| **Sprint 7** | Step 4 portfolio construction (separate `EBIT/TEV` & `E/P` portfolios) | Completed (frozen `2026-07-20` baseline) |
| **Sprint 8A–8C, 8E** | PIT share counts, treasury bound, eligibility, backtest engine, window, metrics, `DEF-6` removal | Completed |
| **Sprint 8D** | `DEF-3` (Criterion 9 guard), `DEF-5` (Criterion 7 1% materiality), externalize `SECTOR_REJECT_RATIO_REVIEW_THRESHOLD` | Approved `2026-08-01`; implementing now |
| **Sprint 9 (9-1B → 9-5B)** | De-adjusted prices, historical market cap, quasi-PIT quarterly/annual, as-of gates, rebalance targets, walk-forward, VN-Index benchmark comparison, Forward Test log (`2026-07-21`) | Completed (diagnostic only; `Known biases` mandatory) |
| **Post-Sprint 9 Hardening** | Audit fixes (`--as-of`, `interest_sign_overrides` in Sprint 5, `FT11` cash-drag transparency, 8A-3B `raw_close`, `src/common/`, walk-forward ablation, CI/CD) | Owner-approved `2026-12-11`; implementing now |

---

## 6. Bias Guardrails & Statistical Discipline (`✅ verified`)

- **Survivorship & Restatement Bias:** Historical `vnstock` data is permanently contaminated (delisted tickers vanish; statements are restated). Every historical backtest report MUST carry a non-empty `Known biases` section and be labelled **diagnostic only**, never expected return.
- **Sample Size Gate:** Every metrics row records `n_periods`; `n_periods < 12` is flagged `SAMPLE_TOO_SMALL_FOR_INFERENCE`.
- **Forward Test (`docs/SPEC_FORWARD_TEST.md`):** Clean, bias-free evidence accumulates forward-only from `2026-07-21` under `data/forward_test/snapshots/`. No alpha conclusion before 3–5 years of history.
- **No Unverified Features:** Volume, foreign flow, momentum, or new filters may NOT be added to production without a pre-registered out-of-sample / walk-forward test and explicit owner approval (`❓ unverified` as of `2026-12-11`).
