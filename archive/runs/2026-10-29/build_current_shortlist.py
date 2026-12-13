from __future__ import annotations
from pathlib import Path
import sys,json,argparse,math
import pandas as pd
ROOT=Path(__file__).resolve().parents[1]/'screener_repo';sys.path.insert(0,str(ROOT))
from src.data.finance_client import normalize_financial_statement
from scripts import build_sprint5_valuation as v
from scripts import build_sprint9_3_historical_valuation as h
from scripts import build_sprint9_4a_value_candidates as c
from scripts import build_sprint9_5a_rebalance_targets as t
from src.backtest.eligibility import compute_eligibility
from src.backtest.engine import load_engine_config
P=Path(__file__).resolve().parent;ASOF='2026-10-29'

def build(partial=False):
 manifest=json.loads((P/'current_input_manifest.json').read_text())
 records={(r['ticker'],r['operation']):r for r in manifest['records']}
 pool=pd.read_csv(P/'fetch_candidates.csv');coverage=pd.read_csv(P/'coverage_initial.csv',keep_default_na=False)
 expected={(x,op) for x in pool.ticker for op in ['income_statement','balance_sheet','company','ohlcv']}
 missing=expected-set(records)
 if missing and not partial:raise RuntimeError(f'RUN_NOT_COMPLETE: {len(missing)} operations still pending')
 pubs=json.loads((P/'publication_dates.json').read_text())
 run_cfg=json.loads((P/'run_config.json').read_text())
 archive=pd.read_csv(ROOT/'data/fundamentals/quarterly_pit/2026-07-26/quarterly_items_point_in_time.csv.gz')
 archive['report_period']=archive.quarter.astype(str).str.replace('-','',regex=False)
 archive['period_type']='QUARTER'
 gates=pd.read_csv(P/'annual_gates.csv')
 cfg=load_engine_config(ROOT/'config/screener.yaml')
 overrides=h.load_interest_overrides()
 vals=[];liq=[];audits=[];diffs=[]
 for x in pool.itertuples(index=False):
  ticker=x.ticker;rec=[records.get((ticker,op)) for op in ['income_statement','balance_sheet','company','ohlcv']]
  base={'ticker':ticker,'exchange':x.exchange,'icb2':x.icb_name,'source':'vnstock_VCI_raw_statements_KBS_profile_and_quote','as_of':ASOF,'evaluation_date':ASOF,'data_status':'OK','reject_reason':''}
  if any(r is None for r in rec):base.update(data_status='PENDING',reject_reason='FETCH_NOT_FINISHED');vals.append(base);continue
  if any(r['data_status']!='OK' for r in rec):base.update(data_status='API_ERROR',reject_reason='; '.join(r['operation']+':'+r['reject_reason'] for r in rec if r['data_status']!='OK'));vals.append(base);continue
  income_rec,balance_rec,company_rec,quote_rec=rec
  try:
   fresh=[]
   for op,stype in [('income_statement','INCOME_STATEMENT'),('balance_sheet','BALANCE_SHEET')]:
    r=records[ticker,op];raw=pd.read_csv(P/r['path'])
    d=normalize_financial_statement(raw,ticker=ticker,statement_type=stype,company_type='NON_FINANCIAL',source='vnstock_VCI_live_2026-10-29',as_of=ASOF)
    if d.empty:
     # Some public tables reuse identifiers on unrelated sub-items; valuation needs only these items.
     # Keep the unmodified raw table and still reject any ambiguity in a required item.
     needed=[v.PBT_ITEM,v.INTEREST_ITEM,v.EARNINGS_ITEM] if stype=='INCOME_STATEMENT' else [v.SHORT_DEBT_ITEM,v.LONG_DEBT_ITEM,v.CASH_ITEM,v.MINORITY_ITEM]
     required_raw=raw[raw.item_id.isin(needed)].copy()
     d=normalize_financial_statement(required_raw,ticker=ticker,statement_type=stype,company_type='NON_FINANCIAL',source='vnstock_VCI_live_2026-10-29_required_valuation_items',as_of=ASOF)
     if not d.empty:base['normalization_scope_note']='Required valuation items normalized; unrelated duplicate identifiers retained in raw response.'
    if d.empty:raise ValueError('AMBIGUOUS_OR_EMPTY_NORMALIZED_STATEMENT:'+op)
    pub=pubs.get(ticker)
    d['publication_date_status']='DEFAULT_PROJECT_LAG'
    if pub and pub['published_date']<=ASOF:
     mask=d.report_period.eq('2026Q3');d.loc[mask,'available_from']=pub['published_date'];d.loc[mask,'publication_date_status']=pub['date_status']
    fresh.append(d)
   fresh=pd.concat(fresh,ignore_index=True)
   supplement_path=P/'official_statement_supplements.csv'
   official=pd.read_csv(supplement_path) if supplement_path.exists() else pd.DataFrame()
   if not official.empty:
    official=official[official.ticker.eq(ticker)&official.available_from.le(ASOF)].copy()
    if not official.empty:
     fresh=pd.concat([fresh,official],ignore_index=True).drop_duplicates(['statement_type','report_period','item_id'],keep='last')
     base['official_supplement_used']=True
     base['official_supplement_source']='|'.join(official.source.unique())
   old=archive[archive.ticker.eq(ticker)&archive.statement_type.isin(['INCOME_STATEMENT','BALANCE_SHEET'])].copy()
   check=old.merge(fresh,on=['statement_type','report_period','item_id'],suffixes=('_old','_new'))
   for row in check.itertuples(index=False):
    a,b=v.integer_value(row.value_old),v.integer_value(row.value_new)
    if a is not None and b is not None and abs(a-b)>1:diffs.append({'ticker':ticker,'statement_type':row.statement_type,'report_period':row.report_period,'item_id':row.item_id,'old_value':a,'new_value':b,'source':'archive_vs_live_VCI','as_of':ASOF,'data_status':'RESTATED_OR_RECLASSIFIED'})
   combined=pd.concat([old,fresh],ignore_index=True).drop_duplicates(['statement_type','report_period','item_id'],keep='last')
   inc=combined[combined.statement_type.eq('INCOME_STATEMENT')];bal=combined[combined.statement_type.eq('BALANCE_SHEET')]
   window=v.select_ttm_window(inc,ASOF,[v.PBT_ITEM,v.INTEREST_ITEM,v.EARNINGS_ITEM])
   if not window.complete:raise ValueError('INCOMPLETE_TTM:'+str(window.missing_periods)+str(window.duplicate_entries))
   pbt=v.item_series(inc,v.PBT_ITEM,window.periods);interest=v.item_series(inc,v.INTEREST_ITEM,window.periods);earn=v.item_series(inc,v.EARNINGS_ITEM,window.periods)
   if not(pbt.complete and interest.complete and earn.complete):raise ValueError('TTM_ITEMS_MISSING')
   hi=inc.assign(quarter=inc.report_period)
   ttm_pbt=h._sum_item(hi,window.periods,v.PBT_ITEM)
   ttm_interest=h._sum_item(hi,window.periods,v.INTEREST_ITEM,absolute=True,interest_overrides=overrides)
   # Exact same trailing twelve-month sum, using a source's revised 9M total plus prior Q4.
   # Do not guess how a cumulative restatement belongs to Q1 versus Q2.
   earnings=sum(earn.values)
   cumulative_path=P/'official_cumulative_supplements.csv'
   if window.periods[0]=='2026Q3' and cumulative_path.exists():
    cumulative=pd.read_csv(cumulative_path)
    cumulative=cumulative[cumulative.ticker.eq(ticker)&cumulative.available_from.le(ASOF)]
    if not cumulative.empty:
     cv=cumulative.set_index('item_id').value.map(v.integer_value).to_dict()
     required={v.PBT_ITEM,v.INTEREST_ITEM,v.EARNINGS_ITEM}
     if not required.issubset(cv) or any(cv[k] is None for k in required):raise ValueError('INCOMPLETE_VERIFIED_CUMULATIVE_SUPPLEMENT')
     base['original_quarterly_sum_pbt']=ttm_pbt
     base['original_quarterly_sum_parent_earnings']=earnings
     ttm_pbt=cv[v.PBT_ITEM]+h._sum_item(hi,['2025Q4'],v.PBT_ITEM)
     ttm_interest=abs(cv[v.INTEREST_ITEM])+h._sum_item(hi,['2025Q4'],v.INTEREST_ITEM,absolute=True,interest_overrides=overrides)
     # The already validated four-quarter window includes this unique non-missing Q4.
     earnings=cv[v.EARNINGS_ITEM]+h._sum_item(hi,['2025Q4'],v.EARNINGS_ITEM)
     base['ttm_source_basis']='VERIFIED_OFFICIAL_9M_PLUS_REAL_PREVIOUS_Q4'
     base['cumulative_restatement_pbt_delta']=ttm_pbt-base['original_quarterly_sum_pbt']
     base['cumulative_restatement_parent_earnings_delta']=earnings-base['original_quarterly_sum_parent_earnings']
   ebit=ttm_pbt+ttm_interest
   base['interest_override_applied']='|'.join(h._interest_override_keys(ticker,window.periods,overrides))
   stock_q=v.latest_eligible_quarter(bal,ASOF)
   if stock_q!=window.periods[0]:raise ValueError('INCOME_BALANCE_QUARTER_MISMATCH:'+str(window.periods[0])+'|'+str(stock_q))
   comps={name:v.component_value(bal,item,stock_q) for name,item in [('short_debt',v.SHORT_DEBT_ITEM),('long_debt',v.LONG_DEBT_ITEM),('cash',v.CASH_ITEM),('minority',v.MINORITY_ITEM)]}
   board_price=v.integer_value(x.close_price);shares=v.integer_value(company_rec['outstanding_shares'])
   base['provider_outstanding_shares']=shares
   base['shares_source']='vnstock_KBS_Company_overview'
   overrides_path=P/'verified_share_overrides.json'
   if overrides_path.exists():
    for share_override in json.loads(overrides_path.read_text()):
     if share_override['ticker']==ticker and share_override['available_from']<=ASOF:
      shares=v.integer_value(share_override['outstanding_shares'])
      base['shares_source']=share_override['source']
      base['shares_override_applied']=True
   if board_price is None or board_price<=0 or shares is None or shares<=0:raise ValueError('INVALID_PRICE_OR_SHARES')
   cap=board_price*shares
   tev=v.calculate_tev(cap,comps['short_debt'][0],comps['long_debt'][0],comps['cash'][0],comps['minority'][0])
   er=v.ebit_tev_exclusion_reason(ebit,tev.value);pr=v.ep_exclusion_reason(earnings,cap)
   price=pd.read_csv(P/quote_rec['path']);price['date']=pd.to_datetime(price.time).dt.strftime('%Y-%m-%d');price['ticker']=ticker
   hist=price[price.date.lt(ASOF)][['ticker','date','volume']]
   eligibility=compute_eligibility(hist,ASOF,min_traded_sessions_12m=cfg.min_traded_sessions_12m,ticker_identity_gap_days=cfg.ticker_identity_gap_days,universe_tickers=[ticker]).iloc[0]
   liquid=quote_rec['sessions_20d']>=run_cfg['min_recent_sessions'] and quote_rec['average_volume_20d']>=run_cfg['min_average_volume_20d'] and quote_rec['adtv_20d_close_proxy_vnd']>=run_cfg['min_adtv20_close_proxy_vnd'] and quote_rec['latest_session']==ASOF
   listed=v.integer_value(getattr(x,'listed_shares',None))
   base.update(quarter=window.periods[0],stock_quarter=stock_q,ttm_quarters='|'.join(window.periods),ttm_pbt=ttm_pbt,ttm_interest=ttm_interest,ebit_proxy_vas=ebit,ttm_earnings_parent=earnings,market_cap_vnd=cap,market_cap_status='OK',price_confidence='OK',price_vnd=board_price,shares_outstanding=shares,shares_observed_as_of=ASOF,provider_profile_as_of=company_rec.get('provider_profile_as_of',''),short_debt_vnd=comps['short_debt'][0],long_debt_vnd=comps['long_debt'][0],cash_vnd=comps['cash'][0],minority_vnd=comps['minority'][0],minority_treatment=tev.minority_treatment,tev=tev.value,tev_status=tev.status,ebit_tev=ebit/tev.value if not er else '',e_p=earnings/cap if not pr else '',ebit_tev_eligible=not bool(er),e_p_eligible=not bool(pr),ebit_tev_exclusion_reason=er,e_p_exclusion_reason=pr,valuation_status='OK' if tev.status=='OK' else 'MISSING_DATA',liquidity_pass=liquid,eligibility_pass=bool(eligibility.eligible),eligibility_reason=str(eligibility.reason),average_volume_20d=quote_rec['average_volume_20d'],adtv_20d_close_proxy_vnd=quote_rec['adtv_20d_close_proxy_vnd'],latest_session=quote_rec['latest_session'],q3_2026_used=window.periods[0]=='2026Q3',publication_date_status=pubs.get(ticker,{}).get('date_status','DEFAULT_PROJECT_LAG'),annual_source_as_of='2026-07-26')
   liq.append({'ticker':ticker,'eligible':bool(eligibility.eligible),'reason':str(eligibility.reason)})
   audits.append({'ticker':ticker,'latest_income_source_quarter':income_rec['latest_quarter'],'latest_balance_source_quarter':balance_rec['latest_quarter'],'ttm_used':window.periods[0],'stock_used':stock_q,'q3_publication_date':pubs.get(ticker,{}).get('published_date',''),'q3_official_links':'|'.join(pubs.get(ticker,{}).get('official_links',[])),'source':'raw_current_manifest_plus_publication_evidence','as_of':ASOF,'data_status':'OK'})
   q3_known_published=bool(pubs.get(ticker,{}).get('published_date',''))
   base['fundamental_freshness']='Q3_2026_USED' if base['q3_2026_used'] else ('Q3_PUBLISHED_PROVIDER_LAG' if q3_known_published else 'Q2_LATEST_AVAILABLE_IN_SOURCE_Q3_NOT_VERIFIED')
   if q3_known_published and not base['q3_2026_used']:
    base.update(data_status='STALE_DATA',reject_reason='Q3_PUBLISHED_BUT_REQUIRED_CURRENT_STATEMENT_ITEMS_UNAVAILABLE')
  except Exception as e:base.update(data_status='MISSING_DATA',reject_reason=type(e).__name__+': '+str(e))
  if base.get('tev_status') not in [None,'OK']:
   base['data_status']='MISSING_DATA'
   base['reject_reason']='TEV_COMPONENTS_MISSING:'+str(base['tev_status'])
  elif base.get('tev') is not None and base['tev']<=0:
   base['valuation_status']='NON_POSITIVE_TEV'
  vals.append(base)
 values=pd.DataFrame(vals);values.to_csv(P/'current_valuations.csv',index=False)
 pd.DataFrame(audits).to_csv(P/'publication_and_period_audit.csv',index=False)
 pd.DataFrame(diffs).to_csv(P/'cached_to_current_differences.csv',index=False)
 valid=values[values.data_status.eq('OK')&values.liquidity_pass.eq(True)].copy() if 'liquidity_pass'in values else pd.DataFrame()
 ranked=[]
 if not valid.empty:
  valuecfg=c.load_config()
  for metric in ['ebit_tev','e_p']:
   r=c.rank_population(valid,metric=metric,population_id='ALL',config=valuecfg,run_date=ASOF)
   r['source']='current_vnstock_values_with_existing_Sprint9_4A_ranking';ranked.append(r)
 ranks=pd.concat(ranked,ignore_index=True) if ranked else pd.DataFrame()
 ranks.to_csv(P/'value_candidates.csv',index=False)
 picked=[]
 if not ranks.empty:
  gate_pass=set(gates.loc[gates.annual_gates_pass.eq(True),'ticker'])
  eligibility=pd.DataFrame(liq)
  for metric in ['ebit_tev','e_p']:
   candidates=ranks[ranks.metric.eq(metric)&ranks.in_cheap_set.eq(True)&ranks.ticker.isin(gate_pass)].copy()
   candidates['_rank_numeric']=pd.to_numeric(candidates.rank_in_population)
   selection=t.select_eligible_targets(candidates,eligibility)
   r=selection.selected.copy();r['selected_by_metric']=metric;picked.append(r)
 selected=pd.concat(picked,ignore_index=True) if picked else pd.DataFrame()
 selected.to_csv(P/'selected_by_metric.csv',index=False)
 if selected.empty:short=pd.DataFrame()
 else:
  summary=selected.groupby('ticker').agg(selected_by=('selected_by_metric',lambda x:'|'.join(sorted(set(x)))),best_value_rank=('rank_in_population','min')).reset_index()
  short=summary.merge(values,on='ticker',validate='one_to_one').merge(gates.drop(columns=['source','as_of','data_status','evaluation_date']),on='ticker',validate='one_to_one')
  short=short.sort_values(['best_value_rank','adtv_20d_close_proxy_vnd'],ascending=[True,False])
  if short.ticker.eq('IDC').any():raise AssertionError('IDC leaked into shortlist')
  if not short.liquidity_pass.all():raise AssertionError('Low liquidity leaked into shortlist')
 short.to_csv(P/'shortlist.csv',index=False)
 complete=not missing
 summary={'as_of':ASOF,'fetch_complete':complete,'pending_operations':len(missing),'listed_stocks':len(coverage),'quote_scope':int(coverage.exchange.isin(['HOSE','HNX']).sum()),'current_input_pool':len(pool),'current_tickers_with_all_fetches_OK':sum(all(records.get((x,op),{}).get('data_status')=='OK' for op in ['income_statement','balance_sheet','company','ohlcv']) for x in pool.ticker),'valuations_OK':int(values.data_status.eq('OK').sum()),'liquid_valuations':len(valid),'shortlist_count':len(short),'shortlist_tickers':short.ticker.tolist() if not short.empty else []}
 (P/'run_summary.json').write_text(json.dumps(summary,ensure_ascii=False,indent=2))
 print(json.dumps(summary,ensure_ascii=False),flush=True)
 if not short.empty:print(short[['ticker','selected_by','quarter','e_p','ebit_tev','average_volume_20d','adtv_20d_close_proxy_vnd']].to_string(index=False),flush=True)
 return values,ranks,short
if __name__=='__main__':
 ap=argparse.ArgumentParser();ap.add_argument('--partial',action='store_true');args=ap.parse_args();build(args.partial)
