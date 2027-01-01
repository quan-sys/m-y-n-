# Changelog

## 2027-01-01 — Kiểm tra nguồn V3 và cổ tức tiền mặt

- Nhận cả hai nhãn Vietcap của chi phí lãi vay trên báo cáo năm, quý và bộ đệm. Trước lần chạy có thể ghi sổ, kiểm tra trực tiếp báo cáo năm của PNJ và PVT vì bộ đệm có thể che lỗi thay đổi tiêu đề.
- Sau khi cổ phiếu HNX chuyển sàn ngày 28/12/2026, kiểm tra từng mã trong danh sách chốt 24/12 thay cho yêu cầu HNX vẫn có trên 200 cổ phiếu. Lệnh kiểm tra nguồn thử riêng VN-Index.
- Chấm điểm có kiểm tra hai kỳ cổ tức SIP và TV2 đã xác minh. Giữ nguyên giá nguồn và sổ cũ, hoãn đo khi giá tại sự kiện không đủ căn cứ. Lệnh đối chiếu riêng so sánh KBS với CafeF theo hai đầu kỳ.
- [Phạm vi và cách kiểm tra](docs/SPEC_NGUON_V3_2027.md). Không đổi tiêu chí xếp hạng V3 hay H1.

## 2026-12-24 — Bỏ thu nhập tài chính ngoài tiền gửi khỏi lợi nhuận lõi (SPEC_LOI_NHUAN_LOI_TAI_CHINH)

- Owner approved the spec on 2026-12-24. New `NORM_FINANCIAL_INCOME: TRAN_TIEN_GUI` and `NORM_CASH_YIELD_CAP: 0.05`: normalized earnings keep
  financial income only up to 5% of year-end cash + short-term investments; normalized EBIT keeps none, since TEV already subtracts cash.
- REASON: V3 removed only "other income", so TIG ranked near the top on income from lending and investments. This is a definition fix;
  the 5% cap is an estimate and was not tuned on past returns.
- `src/kiem_chung/replay.py` pins `GIU_NGUYEN` (the original formula) because the saved annual table lacks `financial_income`.
  Earlier reports stay reproducible; the amended formula has not been tested on past returns.

## 2026-12-24 — Sổ chấm điểm bằng kết quả thật (SPEC_CHAM_DIEM_THAT)

- Owner approved the spec on 2026-12-24. Every live run now also records the main list, the H1 list (M-Score: worst 10% of the day instead
  of -1.78) and the liquid basket in `data/theo_doi/`; new `scripts/cham_diem.py` scores them after 3, 6 and 12 months.
- REASON: H1 passed only on data already looked at many times. Lists written before the result is known are the clean test. The rule for a
  verdict (8 official runs with 12-month results) is fixed now, before any result exists.
- The main list, its gates and thresholds are unchanged. New `TRACK_*` keys in `config/screen.yaml` only drive the ledger.
- `scripts/screen.py` takes "today" in Vietnam time, and returns 3 when the run succeeded but the ledger could not be written.

## 2026-12-23 — V3 trên ~640 mã, sửa giá gốc sai (SPEC_KIEM_CHUNG_QUA_KHU, SPEC_HIEU_CHINH_VIET_NAM 2E)

- CORRECTION: the unadjusted closes in `data/price_history/2026-07-24` are off by more than 20% at 36% of the checked LOW-confidence points.
  The replay now anchors on the published close (`src/kiem_chung/wide_archive.py`, `scripts/kiem_chung_mo_rong.py`). The saved file is unchanged.
- RESULT: with right prices H1 (M-Score worst 10%) passes round 1, H2-H4 still fail. Round 2 on unseen tickers has too few names, so no
  parameter changes. This replaces the "none passed" result below. Report: `docs/BAO_CAO_HIEU_CHINH.md`.

## 2026-12-23 — Thử 4 thay đổi theo nghiên cứu Việt Nam, vòng 1 (SPEC_HIEU_CHINH_VIET_NAM)

- Owner approved the spec on 2026-12-23. New `src/kiem_chung/adjustments.py` and `scripts/hieu_chinh.py` test four fixed changes
  to V3 on the saved 243 tickers. No screener code, formula or threshold changed; `replay.lists_on` was split into `run_on` + lists.
- RESULT: none of the four passed, so the current parameters stay and round 2 is not run. Report: `docs/BAO_CAO_HIEU_CHINH.md`.

## 2026-12-23 — Kiểm chứng quá khứ, lượt sơ bộ (SPEC_KIEM_CHUNG_QUA_KHU, bước 2)

- New `scripts/kiem_chung.py` and `src/kiem_chung/{archive_source,replay,timing,tables}.py`: re-run the unchanged screener
  at 25 quarter-ends (2020-03-31 to 2026-03-31) on the real data already saved in the repository, then measure returns, trough
  timing and signals. No screener code, formula or threshold changed.
- REASON for the `4_CONG` variant: Franchise needs 7 fiscal years and the source starts in 2018, so no ticker can pass all
  six gates before 2024-03-31. F-Score and Franchise only check that enough history exists (spec section 7B).
- Spec section 7 records the deviations and is WAITING FOR OWNER APPROVAL. Preliminary results: `docs/BAO_CAO_KIEM_CHUNG.md`.
- Also covers the 2026-12-19 additions that had no entry: `src/kiem_chung/{returns,market_cap}.py`, `scripts/kiem_chung_hieu_chinh.py`.


## 2026-12-13 — Bộ lọc V3: lợi nhuận bình quân 5 năm, so sánh ngành (SPEC_SCREENER_V3_CHU_KY)

- Owner approved `docs/SPEC_SCREENER_V3_CHU_KY.md` on 2026-12-13 with the default values, adding: "do not
  exclude or penalise a ticker just because it is cyclical". REASON: the first live run (26 names) was dominated
  by cyclical names at a profit peak because cheapness used only trailing-four-quarter earnings.
- New default `RANK_MODE: NORMALIZED_V3`: rank on 5-year average core earnings (other income removed after 20% tax)
  and core EBIT, average percentile of normalized E/P and EBIT/TEV, normalized P/E <= 15, at most 3 names per ICB3
  industry (same cap for every industry; 0 = no cap), 25 names, plus a 15-name near-miss list. `RANK_MODE: TTM_V2`
  keeps the old ranking; `--replay` always uses it, so the 29/10 replay still gives the same 28 names.
- The cyclical-industry label (`CYCLICAL_ICB_CODES`) is information only and never an input to the ranking
  (tested). Cycle context is written in its own column `boi_canh_chu_ky`, separate from the red flags `co_do`.
- New flags: `DINH_CHU_KY` (TTM gross margin > 1.3 x 5-year average and >= 3 points higher), `DAY_CHU_KY`,
  `LN_HIEN_TAI_GAP_BINH_QUAN` (TTM earnings > 2 x average), `PHAT_HANH_NHIEU`, `LICH_SU_NGAN`, `NGANH_CHU_KY`.
- `PHAT_HANH_NHIEU` also requires share-issue proceeds >= 10% of latest equity (`FLAG_DILUTION_MIN_PROCEEDS_TO_EQUITY`).
  REASON: on the 29/10 data, "any proceeds > 0" flagged firms whose capital grew through stock dividends plus small
  employee issues (e.g. FPT, REE). Implementation note added to the spec.
- New outputs `suyt_lot.csv`, `nganh.csv`, `lich_su_ngan.csv`; new columns in `tom_tat.csv`.
- `INDUSTRY_TABLE_SCOPE: ALL_IN_SCOPE` fetches annual statements for every in-scope HOSE/HNX name (first run about
  2–3 extra hours). Annual statements are re-fetched only for a new fiscal year or after `FETCH_ANNUAL_MAX_AGE_DAYS` (120).

## 2026-12-13 — Bộ lọc gọn (SPEC_SCREENER_V2_LEAN, bước 1–4)

- Owner approved `docs/SPEC_SCREENER_V2_LEAN.md` on 2026-12-13, including the repository clean-up. REASON:
  the project is now used only to screen tickers for manual research; the automated portfolio/backtest
  path is no longer used and made the pipeline hard to run.
- Full previous system preserved on branch `archive/quant-full-2026-12` (= `1d9a35f`). A tag was not
  possible from the publishing environment, so a branch is used instead.
- 73 code and test files not used by screening moved (not deleted) to `archive/` with `git mv`.
  `docs/` and `data/` are unchanged.
- New one-command screener `scripts/screen.py` (`src/screen/`), thresholds in new `config/screen.yaml`.
  Formulas, `config/screener.yaml` and the 30%-cheapest / top-20 ranking are unchanged and imported from
  the existing modules.
- Liquidity: REASON for change — the 2026-10-29 overlay cut on one session, so a normally liquid stock
  with one quiet day was excluded. New rule: median 20-session traded value ≥ 3 bn VND (same level as the
  overlay) and ≥ 15 active sessions of 20; applied before statements are fetched.
- Statements: quarterly income/balance, annual income/balance/cash flow are fetched with a disk cache and
  refetched only when a newer period is due (LAG_QUARTER/LAG_ANNUAL) or the cache is older than 30 days.
  Fresh annual statements are merged over the archived annual PIT table; changed values are logged in
  `restatements.csv`.
- Red flags (warnings only, never change a number or remove a ticker): PE_RAT_THAP, QUY_GAN_NHAT_LO,
  GIA_GIAM_MANH_12T, SO_CP_LECH_VON_DIEU_LE, LOI_NHUAN_DOT_BIEN, LAI_NGOAI_CORE_CAO, DONG_TIEN_YEU,
  QUY_CU, GIA_LECH_DON_VI, THIEU_LICH_SU. Thresholds are ⚠️ starting estimates in `config/screen.yaml`.
- 2026-10-29 run scripts, raw inputs and outputs copied to `archive/runs/2026-10-29/` (PDFs excluded);
  its verified manual inputs copied to `manual_inputs/screen/`. Offline replay with the old liquidity
  overlay reproduces the 28-name shortlist with identical order, E/P, EBIT/TEV, TEV and market cap
  (`tests/test_screen.py`).
- Data source change (owner decision 2026-12-13). REASON: vnstock and vnai were removed from PyPI
  (from about 2026-09-25), vnstock releases before generation 6 stopped working on 2026-11-10, and
  vnstock 6 needs a broker API key (FHSC for statements) the owner does not have. The screener now reads
  the same public Vietcap (statements, ICB industries) and KBS (listing, daily prices, outstanding
  shares) web data that vnstock 4.x read, through `src/screen/direct_client.py` (standard library only,
  no new dependency). item_id is the snake_case English title, reproducing every saved vnstock item_id
  (tested on all 2026-10-29 raw statements). ⚠️ These are website data endpoints, not an official open
  API: they can change without notice and may not be covered by the sites' terms of use. Live check:
  `scripts/smoke_direct_sources.py`.
- OPEN QUESTION: `requirements.txt` pins `vnstock==4.0.3`, the 2026-10-29 run used 4.0.9, and on
  2026-12-13 neither `vnstock` nor `vnai` was available on PyPI from the build environment. No dependency
  was changed; the live run must use the owner's existing installation.

## 2026-08-01

- Regenerate the Sprint 5-6 outputs at `--as-of 2026-07-20` on the 153-ticker survivor
  population so the DEF-6 ticker-set guards pass. Measured, not assumed: across the 153
  tickers common to the old and new files, `sprint6_fscore.csv` is identical column for
  column, because the Piotroski criteria are absolute rather than cross-sectional and a
  smaller population therefore changes no score. The only content change is that DGC
  leaves both candidate lists and the next-ranked name takes its slot: PVT enters
  `step2_candidates_ebit_tev.csv` and CTD enters `step2_candidates_ep.csv`, with the
  counts unchanged at 45 and 44 because the 30 percent target shrinks together with the
  eligible pool. Neither name appears in the frozen 2026-07-20 portfolios, which are NOT
  regenerated. No formula, threshold or configuration changed.

- Approve `docs/SPEC_SPRINT_8D.md`. Owner decision closing DEF-5: the 1% materiality threshold applies to BOTH criterion 7 tests, the par-capital increase and the cash proceeds, under one key `CRITERION_7_MATERIALITY_PCT`. Owner's reason: an increase that is too small is not material on either side — a par-capital figure that only nudges is not real dilution, and cash proceeds that only trickle are not a real capital raise. The rule was chosen on what the threshold measures, not on its measured effect. Measured consequence, read and accepted: 21 of 156 rows change branch, 13 to `SCORE_1` and 8 to `UNSCORED`. This entry approves a specification only; no code is implemented by it.
- Approve `docs/SPEC_SPRINT_8E_POPULATION.md` and register DEF-6. Owner decision: the hard-coded survivor population of 156 is REMOVED from all seven scripts that assert it, rather than changed to 153. Owner's reason: 153 is just another ghost number and the 2026-09-30 rebalance would break the pipeline again in exactly the same way; a script must check that it is consistent with `data/screener/step1_survivors.csv`, whatever population Step 1 produced. Two further decisions recorded: the replacement guard compares the ticker SET rather than the row count, which is deliberately stricter than the guard it replaces and means `build_sprint6_franchise.py` will refuse to run until `data/screener/sprint6_fscore.csv` is regenerated; and the stale provenance line ranges in `scripts/build_sprint9_4b_annual_pit.py` are repaired in this block from measured line numbers, never from guessed ones. Scope was widened beyond the four files identified in session 18 to seven, after `fetch_sprint6_annual_history.py`, `analyze_sprint6_annual_history.py` and `fetch_sprint5_market_cap.py` were found to carry the same literal. This entry approves a specification only; no code is implemented by it.
- Amend `docs/SPEC_SPRINT_8E_POPULATION.md` sections 6 and 7 before any code is written; the amendment note is section 12 of that file. Section 6 no longer requires the import blocks of `scripts/build_sprint6_fscore.py` and `scripts/build_sprint6_franchise.py` to keep their line count: that requirement contradicted section 3, which asks for two separate module-level functions and therefore two imported names where one stood before. Owner decision: section 3 wins, the function shape is chosen on readability rather than on holding a line number fixed, and the stale provenance literals in `scripts/build_sprint9_4b_annual_pit.py` are repaired from measured line numbers instead. Section 7 now permits four edited lines across two existing test files rather than one: the `DEF-6` tuple entry in `tests/test_repo_decision_guards.py`, plus the three `expected_count` keyword arguments in `tests/test_sprint5_market_cap.py` that removing the parameter breaks. Measured, not assumed: with the parameter removed and those three arguments deleted, that file runs 6 passed 0 failed and every assertion is byte-identical to `30c4aa9`. Process failure recorded: the first implementing prompt patched both findings into the prompt instead of into the specification; the implementing agent read both, found the disagreement, refused to branch and reported FAIL, which was correct and cost one round. Once a specification is committed, a new finding is patched into the specification, never into the prompt. No code is implemented by this entry.
- Implement DEF-6 from `docs/SPEC_SPRINT_8E_POPULATION.md`: replace all seven literal survivor-population guards with shared ticker-set consistency checks, without introducing a replacement count. Measured provenance repair in `scripts/build_sprint9_4b_annual_pit.py`: F-Score `153-446` becomes `154-447`; Franchise `118-248,398-411` becomes `119-249,396-409`.
- Narrow DEF-6 NA handling to the `ticker` column so blank ticker cells remain rejected without converting other numeric survivor columns and their missing values into text.
  
## 2026-07-31

- Add `data/screener/archive/` to `.gitignore`, create `docs/KNOWN_LIMITS_AND_DEFERRED_DEFECTS.md`, and add `tests/test_repo_decision_guards.py`; no deferred item was implemented and no threshold was changed.

## 2026-07-31 — Cổng cảnh báo HOSE/HNX chạy thật lần đầu

- Merge PR #47 (data/hose-warning-inputs). main = 91e9d58, pytest 490.
- Chạy scripts/run_sprint4_step1_cleaning.py tại EVALUATION_DATE=2026-07-18.
  Survivors 156 → 153. PFD_HIGH_RISK 10 → 13.
  Ba mã bị loại CHỈ nhờ cờ cảnh báo: API, DGC, IDJ.
  FINANCIAL(63)/UPCOM(72)/HIGH_ACCRUAL(42)/M_SCORE(35) không đổi một mã nào.
- GIỚI HẠN ĐÃ BIẾT: diện cảnh báo của Sở trộn lý do tài chính, công bố thông tin
  và quản trị. DGC bị loại vì "chưa họp ĐHĐCĐ thường niên quá 6 tháng", không
  liên quan kiệt quệ tài chính. Quyết định: giữ nguyên, không ngoại lệ theo mã —
  tạo ngoại lệ là đưa phán đoán chủ quan trở lại máy lọc. warnings.csv chưa có
  cột lý do nên chưa đo được tỷ lệ "quản trị" trong 19 mã bị cờ.
- Snapshot forward test 2026-07-21 GIỮ NGUYÊN. Cổng chỉ áp từ kỳ rebalance kế tiếp.

## 2026-07-30

- Reclassify HAG 2026Q1 as a verified SUBTRACT override using the 2026-04-30 CafeF evidence that identifies the waived interest and the matching committed net financial-expense credit.

## 2026-07-29

- Add a reviewable interest-sign override input, apply only the verified HAG 2023Q4 SUBTRACT treatment in Sprint 9-3 valuation builds, and retain the default absolute-interest behavior for all other committed rows.

## 2026-07-28

- Restore the HQC zero-target evidence, add direct production-path coverage for TTM contamination, and document the positive-interest harm channel without changing production data, formulas, thresholds, or configuration.
- Correct the interest-sign diagnosis selected-basket impact to use each target's committed four-quarter TTM window, separate flag exposure from the EBIT/TEV harm channel, and add HAG sensitivity-only evidence without changing production data, formulas, thresholds, or configuration.
- Diagnose all committed quarterly rows where absolute interest expense exceeds absolute financial expense, record raw-sign evidence, selected-basket exposure, the four previously unexplained cases, and HQC FY2024 non-positive net sales without changing any production data, formula, threshold, or configuration.
- Build observed VNINDEX execution-date benchmark-comparison diagnostics from the committed walk-forward NAV series and benchmark-history probe output, including a separately labelled nominal-date alignment diagnostic and geometric cumulative excess only; no ranking, selection, recommendation, or risk-adjusted performance metric.
- Probe VCI VNINDEX daily-history availability with one full-range request, one request per calendar year, and one widest-range request; record the returned 2004-01-05 to 2026-07-24 index-points series and no performance comparison.
- Add the Sprint 9 forward-test measurement step: one refetch per distinct ticker reads both adjusted prices from the same series, records audit drift and missing sessions without price filling, and writes a separately labelled dry-run measurement with no performance conclusion.
- Relabel the Sprint 9-4C six-condition count as tickers clearing four exclusion gates with computable F-Score and Franchise values; no gate predicate, threshold, or output number changes.
- Build the Sprint 9-5A point-in-time rebalance target table across eight value/gate configurations, applying volume-session eligibility before the existing-rank cut and retaining pool diagnostics, with no price, return, portfolio-value, or performance result.
- Build Sprint 9-5B walk-forward engine and imported-metrics diagnostics from the committed 9-5A target table, retaining the settled evaluation grid; execution waits up to eight market sessions for every carried holding to trade, while a newly selected unpriced name remains cash and is reported without interpolation or any investment recommendation.

## 2026-07-27

- Build the Sprint 9-4C as-of gate table for the 243-ticker annual PIT universe across the 28 walk-forward dates plus one reconciliation-only date, importing the existing accrual, Beneish, distress, F-Score, and Franchise functions; retain UNSCORED and TEV-collapse-flagged rows, add only the TEV-collapse configuration key, reconcile against the committed single-date outputs, and add no portfolio, ranking, return, or backtest.
- On owner approval dated 2026-07-27, add `DISTRESS_REQUIRE_HOSE_WARNING` so the Sprint 9-4C point-in-time distress gate can score from accumulated loss and negative equity when historical HoSE warning data is absent, while the Step 1 production default remains three-signal.

## 2026-07-26

- Build the Sprint 9-4B annual quasi point-in-time fundamentals table for the 243 screener-relevant tickers from the existing FinanceClient annual extended-history path, with dedicated resumable run-state cache, 32 emitted items (REQUIRED_ITEMS v1 plus `common_shares` for Piotroski F-Score), raw-VND units, and gate-input buildability measurements only.
- Build the Sprint 9-4A value-only point-in-time candidate rankings for EBIT/TEV and E/P across four independently measured data-quality populations, with tied percentiles, imported cheap-set and pool-depth thresholds, and no cleaning, quality, portfolio, or backtest step.
- Build the Sprint 9-3 historical valuation diagnostic table from the two committed point-in-time inputs, with an auditable thousand-VND-to-VND bridge, availability-safe TTM windows, EBIT_PROXY_VAS, TEV, E/P, quality flags, and no ranking or backtest.
- Build the 243-ticker Sprint 9-2B quarterly quasi point-in-time table for the eight raw downstream financial-statement items, with resumable per-ticker cache, deterministic gzip output, calendar-year coverage, gap diagnostics, and no derived valuation figures.

## 2026-07-25

- Route quarterly financial statements through the provider's extended-history gateway to avoid the vnstock 4.0.3 client-side four-period truncation.

## 2026-07-22

- Correct the Sprint 8A-2 acceptance rule by separating below-par split/bonus signatures from above-par treasury-share limitations, and emit annual shares issued without inferring shares outstanding.
- Probe whether the existing annual VCI balance-sheet path exposes point-in-time share capital across the 378-ticker universe, measuring the 10,000 VND par-value assumption without computing historical valuation.
- Stop reporting target-list length as a measured candidate-pool size when no pool input was supplied, and route engine window flags through the single Sprint 8C threshold implementation.
- An `assert` is removed by the interpreter when Python runs with `-O`, so the only look-ahead guard in the engine would silently disappear in an optimised run. A `raise` cannot be stripped.
- Add the Sprint 8C runtime start-window and selectivity thresholds for economic meaning before any performance run: a 1.5x candidate pool still discards one third when selecting 20 of 30 names, while selection ratios above 0.70 are reported as low selectivity.
- Add Sprint 8B point-in-time eligibility and mechanical portfolio-engine configuration; the 0.3% per-side brokerage fee, 0.1% sell tax, and T+2 settlement lag are explicit owner-supplied estimates that remain unverified against a published fee schedule, while no existing screener value changes.

## 2026-07-20

- Build Sprint 6 Franchise Power and composite quality from the existing local annual cache, with arithmetic ROC scoring, diagnostic geometric ROC, population margin stability, tied percentiles, and separate unchanged candidate-list ranks.

- Build the nine settled Sprint 6 F-Score criteria for all 156 survivors from the existing local annual cache, with explicit UNSCORED handling and no Franchise Power, composite quality, or financial-data network call.

- Extend the VCI annual production fetch to eight-period history, preserve the prior cache, measure restatements and coverage for all 156 survivors, and settle the fourth criterion-7 branch without computing production quality.

- Probe annual VCI/TCBS history for the five fixed tickers, settle Sprint 6 net-income and criterion-7 rules, and extend the local 156-row readiness audit with four criterion-7 branches; no production score, ranking, or recommendation.

- Specify Sprint 6 quality definitions and owner-approval gate, audit all 156 survivors from local annual data, and investigate all 44 Sprint 5 interest-expense anomaly rows without computing production quality.

- Build Sprint 5 Step 2 production EBIT/TEV and E/P candidates from 156 survivors with calibrated KBS market cap, point-in-time TTM guards, complete intermediate evidence, anomaly logging, and no Sprint 6 work.

## 2026-07-19

- Calibrate the KBS current-price/share contract in VND, resolve the VAS interest-expense sign rule, and add a resumable guarded 156-survivor market-cap fetch; no valuation, ranking, threshold, or Sprint 6 change.
- Probe public current-market-cap sources for VNM/FPT/VCB, stop before the 156-ticker fetch because unit/share/as-of proof is insufficient, and classify the HAG/IDI/DTD cached interest-sign anomalies as source-ambiguous; no valuation or ranking.
- Correct the Sprint 5 valuation spec and cache-only audit to freeze parent-attributable E/P, bind the VAS EBIT proxy, and block production EBIT on mixed real-cache interest-expense signs; no valuation or refetch.
- Specify Sprint 5 Step 2 valuation bindings and add a reproducible cache-only readiness audit; no valuation, ranking, candidate list, live API call, or config change.

## 2026-07-18

- Complete Sprint 4 Step 1 cleaning from the reviewed annual cache: run the five fixed-order filters, write survivor/reject and sector-diagnostic outputs, additively extend reject history with audit fields, and record test and review evidence; no live API call or merge.
- Prepare Sprint 4 Step 1 cleaning inputs from the existing point-in-time annual cache, fix independent distress signals, record the owner-approved HIGH_ACCRUAL UNION rule and reporting rules, and add VNM formula evidence; no five-filter run or live API call.

## 2026-07-17

- Added a consolidated 2026-07-17 project handoff that supersedes the older
  2026-07-15 handoff, preserves every owner-approved Sprint 3 decision and
  result, identifies the authoritative files for a new chat, and records the
  exact hard stop before PR merge or Sprint 4.
- Completed the owner-approved full `ACCEPTED` universe Sprint 3 run with
  controlled public-API batching and cache reuse: 378 tickers, including 315
  non-financial coverage candidates and 63 financial-sector raw-fetch-only
  tickers. No threshold or screener configuration value changed.
- Measured `REQUIRED_ITEMS` v1 coverage at 308/315 non-financial tickers, or
  97.777777777778%, above the 90% Definition of Done gate. The seven honest
  failures are AGX, BAF, DBC, DSH, GTD, ODE, and TAB; the detailed report keeps
  each provider-missing or `REQUIRED_ITEM_AMBIGUOUS` reason instead of guessing.
- Audited 271,862 normalized fundamentals rows: zero missing `report_period`,
  zero missing `available_from`, and zero 30/60/90-day lag mismatches. All 63
  financial-sector tickers completed their three raw fetches.
- Wrote point-in-time universe and reject snapshots for the run spanning
  2026-07-16 and 2026-07-17, and recorded the first snapshot as 2026-07-16.
  The full fixture-only pytest suite is green at 100% with exit code 0.
- Kept PR #1 unmerged and stopped before Sprint 4 for owner and mentor review.
- Sprint 3 CLOSED — full ACCEPTED universe REQUIRED_ITEMS v1 coverage 97.78%, PR #1 merged.
- Specify Sprint 4 step-1 cleaning (accruals STA/SNOA, Beneish M-Score, distress PFD); spec only, no implementation.
- Revise Sprint 4 step-1 cleaning spec to freeze AQI/TATA inputs and block the net-debt-to-EBITDA sub-signal pending an owner-approved cap; spec only, no implementation.
- Authorize Sprint 4 Step 0 to fetch annual fundamentals with the unchanged Sprint 3 client and report annual N/N−1 coverage before any cleaning-filter implementation.

## 2026-07-16

- Ran the owner-approved controlled live validation on 12 existing `ACCEPTED`
  non-financial sample tickers: FPT, CSM, DVP, C32, VOS, PHR, DP3, DHC, DRC,
  VCS, TLH, and HID. All 36 quarterly statement requests were fresh public VCI
  fetches with 2.8-3.6 second polite sleeps and were cached by content hash.
- Verified all 156 ticker-item checks for the 10 income-statement and 3
  cash-flow `REQUIRED_ITEMS` v1 fields are present and unique in the live raw
  responses. Across all three statements, all 372 ticker-item checks are
  `PRESENT_UNIQUE`; there are no missing or newly duplicated required items.
  The full-universe coverage job, thresholds, Sprint 4, and PR merge remain
  untouched pending owner review.
- Corrected Rule A's production identity input from gross `inventories` to the
  spec-approved `inventories_net`. This is an accounting bug fix: current
  assets contain inventory after its loss provision, and the cached rows prove
  `inventories + provision_for_decline_in_inventories = inventories_net`.
  `IDENTITY_TOL=0.01`, `IDENTITY_MIN_PERIODS=3`, `IDENTITY_MARGIN=5.0`, and
  `DUP_MATERIALITY_EPS=0.01` are unchanged.
- Recomputed rather than forced the affected fixture expectations. Mean
  absolute inventory provision as a share of current assets is C32 2.8249%,
  VCS 1.2388%, PVC 2.3986%, DRC 0.3106%, TLH 1.3393%, CTF 0.1550%, VHC
  1.7733%, and HT1 0.5329%. With net inventory, each cached identity winner is
  exact across all four periods and its different-STI rival remains positive,
  so these cases now exercise the unchanged per-item margin path. The cached
  report records the before/after errors and provision values verbatim.
- Added the cache-only 40-ticker `REQUIRED_ITEMS` v1 verification report and
  CSV evidence. The run performs no network calls, records uncached statements
  as absence of cached evidence rather than provider absence, and stops before
  the full-universe >=90% gate.
- Added the owner-mentor-delivered, versioned `REQUIRED_ITEMS` v1 spec constant
  exactly as supplied: 18 balance-sheet, 10 income-statement, and 3 cash-flow
  `item_id` values. No mapping was re-derived from display names.
- Documented mandatory `other_current_assets` and optional
  `held_to_maturity_investment` as fetch helpers outside formula coverage;
  missing the mandatory helper makes Rule A ambiguous rather than guessable.
- Limited whitelist completeness coverage to `ACCEPTED` non-financial tickers
  while retaining raw-fetch obligations and universe membership for financial
  templates.
- Recorded the five owner-approved input caveats for the broader tax-payable
  approximation, current-versus-legacy minority interests, price-API share
  counts, EBIT construction, and the M-Score DEPI approximation.
- Changed the next validation gate to a cached-first 40-ticker per-item report
  followed by a hard stop before any full-universe run. Thresholds, code,
  schema, normalization, and Sprint 4 remain unchanged in this spec-only step.

## 2026-07-15

- Implemented the approved R1 per-item margin so a candidate is compared only
  with combinations that change that same source row; this removes false
  ambiguity such as VNM without changing the 1% identity tolerance or 5x margin.
- Implemented R2 with `DUPLICATE_VERIFIED_IDENTICAL` and complete source-value
  logging because numerically identical duplicate rows contain no disagreement.
- Added `DUP_MATERIALITY_EPS=0.01` to configuration and implemented R3 only
  after the unchanged identity tolerance passes; this permits auditable small
  candidate differences while leaving material or poor-fitting cases ambiguous.
- Approved a spec-only refinement from combination-level to per-item identity
  margins. Reason: VNM's correct short-term-investment row beat every rival
  short-term-investment row by about 208x, but the former comparison incorrectly
  rejected it because another combination changed only `other_current_assets`.
- Approved identical-duplicate verification before identity scoring. Reason:
  rows with the same reported values in every period contain no numerical
  disagreement, so collapsing them is auditable without guessing.
- Added the proposed named `DUP_MATERIALITY_EPS=0.01` rule for Rule A candidates.
  Reason: immaterial row differences up to 1% of current assets may use the best
  identity row, while a failed 1% identity fit still remains ambiguous; the
  existing `IDENTITY_TOL` and `IDENTITY_MARGIN` values are unchanged.
- Implemented the owner-approved value-based duplicate resolution for required
  balance-sheet items. Identity winners require at least three periods within
  1% and a 5x mean-error margin; these named values live in
  `config/screener.yaml` so later changes cannot be hidden in source code.
- Added the safety rule that duplicated identity inputs may be collapsed only
  when their reported values are identical in every period; conflicting inputs
  produce `REQUIRED_ITEM_AMBIGUOUS` rather than extending the search or guessing.
- Recorded the real VCI duplicate-`item_id` investigation for VNM, HPG, FPT,
  and VCB in `docs/SPRINT_3_DUPLICATE_ITEM_ID_INVESTIGATION.md`.
- Documented the root cause in pinned `vnstock==4.0.3`: distinct provider fields
  can collapse to the same normalized English display-name identifier while the
  supported public output drops the original provider field and parent context.
- Added the approved weekly point-in-time selection rule: keep the 30/60/90-day
  lags, select only `available_from <= as_of`, and use
  `NO_NEW_FINANCIAL_REPORT` as an explanation without changing valid data from
  `data_status=OK`.
- Added the approved whitelist-normalization policy and coverage definition, but
  did not implement them because the minimum confirmed NOA/SNOA required items
  `short_term_investments` and `preferred_shares` were duplicated for VNM, HPG,
  and FPT.
- Recorded that `provider_item_id` remains a proposal only; the schema is
  unchanged pending a supported public identifier and real smoke verification.
- Kept Sprint 3 incomplete, the draft PR unmerged, and Sprint 4 not started.

## 2026-07-14

- Added `src/data/finance_client.py` on the public `vnstock.api.Finance`
  interface with fixture-tested quarterly/yearly balance sheet, income
  statement, and cash-flow retrieval.
- Added LONG-to-tidy normalization keyed on `item_id`, conservative
  `available_from` lags, raw-VND magnitude checks, explicit error statuses,
  secret redaction, and content-addressed immutable observations.
- Added full-universe point-in-time snapshots under
  `data/snapshots/YYYY-MM-DD/`; limited diagnostic runs are excluded and
  conflicting same-date observations fail explicitly.
- Corrected market-cap proxy units to shares × price × 1000 and renamed the
  source marker to `SHARES_X_LAST_CLOSE_X1000_PROXY`.
- Added explicit market-cap request limits to M0 and weekly runtime paths;
  weekly live market-cap requests now default to zero.
- Added `scripts/smoke_vnstock_finance.py` for the separate ≥3 ticker live API
  check, including raw response shape and returned-period evidence.
- Preserved raw financial responses before normalization and added redacted
  `failure.json` evidence when validation rejects a response.
- Ran the public VCI smoke path for VNM, FPT, and VCB: 12/18 requests normalized;
  six balance-sheet responses failed honestly because provider `item_id` values
  were duplicated. All raw responses returned exactly 4 periods.
- Probed the public KBS finance source for VNM quarterly balance sheet; it
  returned an empty `[0, 0]` response with 0 periods and `MISSING_DATA`.
- Verified VNM Q1 2026 net sales against CafeF at `16,148,657,871,623` raw VND.
- Documented a VNM 2020 corporate-action comparison showing that historical VCI
  OHLC is retroactively adjusted rather than raw.
- Added fixture-only finance tests covering all statement types, 30/60/90-day
  lags, missing values, duplicate keys, unit traps, cache immutability,
  `API_ERROR`, `STALE_DATA`, secret redaction, and public API routing.
- Upgraded `data_contract.md` to v2 for fundamentals, snapshots, price units,
  provider findings, restatement bias, and unresolved price-adjustment status.
- Added `docs/SPEC_SPRINT_3.md` for the financial-statement data layer,
  point-in-time availability rules, universe snapshots, controlled market-cap
  retrieval, price-unit verification, and explicit Sprint 3 exclusions.
- Expanded `AGENTS.md` with the master-plan constraints, non-coder spec review
  requirement, and GitHub secret-safety publishing rules.
- Hardened `.gitignore` against local Python environments, `.env` secrets, and
  private key files while allowing a non-secret `.env.example` template.

## 2026-07-05

- Added Sprint 2.7 web driver research archive and cross-check workflow.
- Added driver research schema, ChatGPT web research prompt, and cross-check guide.
- Added scripts to build driver research placeholders, validate saved research, and summarize research status.
- Updated weekly workflow to create `driver_research_todo.md` and pending driver research placeholders.
- Added tests for driver research template generation, validation, summary, and workflow integration.
- Added Sprint 2.5 weekly analyst workflow documentation.
- Added ChatGPT handoff template and handoff builder.
- Added weekly workflow script for existing-report validation and handoff generation.
- Added sample final AI sector report structure without market conclusions.
- Added tests for handoff and weekly workflow safety.
- Added Sprint 2.4 AI analyst report template, prompt, web research checklist, and validation checklist.
- Added AI package validator for required files, schemas, sector counts, driver map counts, and metadata consistency.
- Added tests for AI package validation and AI report documentation safety.
- Added Sprint 2.3 AI-ready weekly package outputs: `AI_INPUT_SUMMARY.md`, `README_FOR_AI.md`, `sector_cycle_signals.csv`, and `sector_driver_map.csv`.
- Added deterministic candidate sector-cycle labels with confidence and warning flags.
- Added sector-level driver map for later public web research without fetching or inventing live driver values.
- Updated weekly metadata and report text to expose AI-package status while keeping cap-weight skipped when market-cap coverage is incomplete.
- Added Sprint 2.2 market-cap investigation support in weekly reporting.
- Added weekly market-cap enrichment from company overview with `SOURCE_REPORTED_MARKET_CAP` and `SHARES_X_LAST_CLOSE_PROXY` markers.
- Added controlled cap-weight skip fields: market-cap coverage, `cap_weight_status`, and `cap_weight_reason`.
- Updated market-cap source markers and tests to avoid unflagged proxy data.
- Hardened Sprint 2.1 weekly OHLCV fetch accounting with fetched/cached/stale/API_ERROR counts.
- Added quote-source fallback for ticker and index history fetches.
- Added `UNIVERSE_EQUAL_WEIGHT_PROXY` relative-strength fallback when VNINDEX/VN30 are unavailable.
- Extended `data_quality.csv` with cache/stale/error tickers, `index_source`, and `cap_weight_available`.
- Clarified in the weekly report that cap-weight returns remain `N/A (MISSING_DATA)` when M0 `market_cap` is blank.
- Added Sprint 2.1 unit tests for index proxy fallback, data-quality cache/error fields, and report context.

## 2026-07-04

- Added M0 hardening documentation in `docs/SPEC_MVP.md`.
- Added `data_contract.md` for universe and reject output schemas.
- Confirmed dependency and project metadata files are line-formatted and valid.
- Kept scope limited to M0 universe building and fixture-based tests.
- Switched the vnstock wrapper defaults to VCI for listing, quote, and company data.
- Added VCI long-format ICB pivoting into `icb2/icb3/icb4`.
- Added `UNSUPPORTED_EXCHANGE` rejection for stock rows outside HOSE/HNX/UPCOM.
- Added market cap proxy support with `mktcap_shares_x_close_proxy` source marker.
- Added mock tests for real VCI API shapes and a real API smoke script.
- Verified `scripts/smoke_vnstock.py` against real VCI API: 3,467 raw symbol rows, 1,745 stock rows, 7,748 raw ICB rows, and 1,745 tickers mapped to ICB2.
- Added `--limit` runtime option, slower sequential request pacing, per-run raw/stock/ICB2 summary counts, and soft-stop handling for consecutive API errors.
- Fixed VCI price-history unit handling for ADTV proxy by using `close * volume * 1000` when prices are quoted in thousand VND.
- Made market cap fetching optional via `--fetch-market-cap` to reduce M0 API pressure; default outputs leave `market_cap` blank instead of fabricating it.
- Verified full `scripts/run_universe.py` run: 3,467 raw symbols, 1,745 stock symbols, 1,729 tickers with ICB2, 378 accepted rows, 1,367 rejected rows, and all 19 ICB2 sectors covered. Top rejects were `LOW_LIQUIDITY`, `UNSUPPORTED_EXCHANGE`, `MISSING_PRICE_6M`, and 1 `API_ERROR`.
- Added Sprint 2 MVP `scripts/run_weekly_mvp.py` and `src/weekly.py` for indicator-only weekly ICB2 sector reporting.
- Added Sprint 2 outputs under `reports/<YYYY-MM-DD>/`: `WEEKLY_REPORT.md`, `sector_summary.csv`, `sector_indicators_tier1.csv`, `data_quality.csv`, and `run_metadata.json`.
- Added sector-level tier 1 indicators: equal-weight returns, optional cap-weight returns, VN-Index relative strength, MA breadth, 52w drawdown/low distance, liquidity trend, and non-annualized 20d volatility.
- Added data quality coverage gates and `confidence_lite` as a data-confidence measure, not an investment score.
- Added Sprint 2 unit tests for indicators, missing-data handling, report safety, quality coverage, and run metadata.
