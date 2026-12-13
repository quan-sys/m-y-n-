# Current full-market run — 2026-10-29

## Scope
Refresh the full stock listing, apply existing v1 exchange/financial exclusions, reuse reviewed annual history whose fiscal year remains the latest annual year, recompute the existing six gates at the current evaluation date, refresh price/volume/share-count/quarterly statements for eligible liquid names, rank using existing EBIT/TEV and E/P functions and the original 30% cheap set then top-20-per-metric union.

## Data Rules
Never invent values or replace unknowns with zero. Keep source, as_of, data_status and reject_reason. Existing source has a guest cap of four periods; names without required franchise history remain MISSING_HISTORY, not assumed to pass. Retain all market names in coverage/reject logs. Do not call ratio(). VCI raw statements are VND; KBS history prices are thousand VND. Use actual filing date when verified, otherwise original publication lag. Q3 rows not yet eligible under the lag stay excluded until a source-backed filing date exists. Historical archived rows may complete a rolling window but must retain their original source/date.

## Required Output Schema
Coverage log for all listed stocks; current scope table; annual gate evidence; raw observations; current valuations; metric candidates; final shortlist and liquidity watchlist, with explicit missing data reasons and cutoffs. Existing project schemas remain unchanged; outputs live in this separate run directory.

## Required Local Checks
Full listing/exclusion counts reconcile; unique ticker keys; current six-gate calculations use imported repository functions; price and financial units verified against saved real responses; no forbidden IDC in final shortlist; no low/very-low-liquidity names in analysis list; data-date and publication checks.

## Must NOT Include
No new scoring formula, trading, orders, backtest, silent dependency or core-model config changes, or claims that missing-data names were financially screened successfully.

## Research liquidity overlay
Owner authorized prioritizing stocks with reasonably high volume. Require current-session volume >=100000 shares and actual traded value >=3000000000 VND as an initial practical exclusion; successful candidates must additionally have >=20 recent sessions, average volume >=100000 and close-times-volume ADTV proxy >=3000000000 VND. The initial-session criterion can exclude a normally liquid stock on a quiet day; log this explicitly. This overlay is not represented as a historic model rule.
