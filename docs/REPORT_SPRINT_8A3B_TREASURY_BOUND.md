# Sprint 8A-3B Treasury Upper Bound

ESTIMATE: This is a ONE-SIDED UPPER BOUND on the treasury-share fraction of issued shares, valid only when the repurchase price was at least par. The below-par test uses calendar-year traded prices as a PROXY and cannot see the actual repurchase date.

## N1 — Reason counts

- BOUND_OK: 501
- BELOW_PAR_EXCLUDED: 198
- PRICES_MISSING: 11
- PAID_IN_CAPITAL_MISSING: 62
- selected_total: 772
- reason_count_sum: 772

## N2 — Tickers with at least one BELOW_PAR_EXCLUDED year

ASP, BDT, CRE, DAG, DST, DXG, ELC, FCN, GVR, HAG, HAH, HHS, HID, HQC, HSG, ITA, ITC, ITD, LCG, LDG, LDP, MCP, NAF, NKG, NTL, OGC, POM, PPC, PSD, PSH, PVC, PVD, PVX, QCG, QNS, SCR, SHI, SMC, TLH, TNA, TPC, TTF, TVC, UNI, VC7, VHE, VIP, VIT, VTO

## N3 — BOUND_OK distribution

- min: 8.5E-9
- median: 0.004645046167337815401792682192
- p90: 0.2256833493395234135026723631
- max: 0.7840469132332344962462936092
- share_below_1pct: 0.5788423153692614770459081836

## N4 — ABT 2018 worked line

| ticker | year | paid_in_capital_vnd | absolute_treasury_cash_vnd | upper_bound_fraction | below_par_excluded |
|---|---:|---:|---:|---:|---|
| ABT | 2018 | 141072070000.0 | 98896574474.0 | 0.7010358214351005128088075832 | false |
