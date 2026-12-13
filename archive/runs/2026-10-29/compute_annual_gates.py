from pathlib import Path
import sys,json
import pandas as pd
ROOT=Path(__file__).resolve().parents[1]/'screener_repo';sys.path.insert(0,str(ROOT))
from scripts import build_sprint9_4c_gates_as_of as g
P=Path(__file__).resolve().parent
run_config=json.loads((P/'run_config.json').read_text())
u=pd.read_csv(P/'listing.csv');i=pd.read_csv(P/'industries.csv');b=pd.read_csv(P/'price_board_all.csv')
i=i[i.icb_level.eq(2)&i.symbol.notna()&~i.com_type_code.eq('QU')].drop_duplicates(['symbol','icb_code'])
if i.symbol.duplicated().any():raise ValueError('Conflicting ICB2 classification')
stocks=u[u.type.eq('stock')].copy();stocks=stocks.merge(i[['symbol','icb_name','com_type_code']],on='symbol',how='left',validate='one_to_one')
stocks=stocks.merge(b.drop(columns='exchange'),on='symbol',how='left',validate='one_to_one')
stocks['ticker']=stocks.symbol;stocks['source']='vnstock_KBS_listing_and_board_VCI_industries';stocks['as_of']='2026-10-29';stocks['data_status']='OK'
financial=stocks.icb_name.str.upper().isin(['NGÂN HÀNG','BẢO HIỂM','DỊCH VỤ TÀI CHÍNH'])
stocks['reject_reason']=''
stocks.loc[stocks.exchange.eq('UPCOM'),'reject_reason']='UPCOM_EXCLUDED_V1'
stocks.loc[stocks.reject_reason.eq('')&financial,'reject_reason']='FINANCIAL_SECTOR_EXCLUDED'
stocks.loc[stocks.reject_reason.eq('')&stocks.icb_name.isna(),'reject_reason']='MISSING_INDUSTRY'
stocks.loc[stocks.ticker.eq('IDC'),'reject_reason']='IDC_EXCLUDED_BY_USER'
stocks['current_liquidity_pass']=(stocks.volume_accumulated.ge(run_config['initial_session_min_volume'])&stocks.total_value.ge(run_config['initial_session_min_actual_value_vnd']))
annual=pd.read_csv(ROOT/'data/fundamentals/annual_pit/2026-07-26/annual_items_point_in_time.csv.gz',dtype={'fiscal_year':str})
scope=set(stocks.loc[stocks.reject_reason.eq(''),'ticker'])
a=annual[annual.ticker.isin(scope)].copy();cfg=g.load_config();records=[]
for ticker,rows in a.groupby('ticker'):
 s=g.select_as_of_annuals(rows,'2026-10-29')
 step,inputs,fscore,fsstatus,rocyrs,rocmean,margin,frstatus=g._calculate_selection(s,config=cfg)
 d=step['DISTRESS']
 r={'ticker':ticker,'evaluation_date':'2026-10-29','annual_n':s.annual_n,'annual_n_minus_1':s.annual_n_minus_1,'sta':step['STA'].value,'sta_status':g._result_status(step['STA'],s.pair_reason),'snoa':step['SNOA'].value,'snoa_status':g._result_status(step['SNOA'],s.pair_reason),'m_score':step['M_SCORE'].value,'m_score_status':g._result_status(step['M_SCORE'],s.pair_reason),'distress_status':'SCORED' if d.is_sufficient else 'UNSCORED_'+str(d.reason),'distress_high_risk':d.high_risk,'fscore_status':fsstatus,'fscore_total':None if fscore is None else fscore['F_SCORE_POINTS'],'franchise_status':frstatus,'franchise_roc_years':rocyrs,'franchise_roc_mean':rocmean,'franchise_margin_stability':margin,'source':'reviewed_annual_pit_2026-07-26_recomputed_with_existing_repo_functions','as_of':'2026-10-29','data_status':'OK','annual_source_as_of':'2026-07-26'}
 records.append(r)
d=pd.DataFrame(records);d=g.apply_within_date_percentiles(d,cfg)
d['annual_gates_pass']=[g._all_six_pass(r) for r in d.itertuples(index=False)]
d.to_csv(P/'annual_gates.csv',index=False)
stocks=stocks.merge(d[['ticker','annual_gates_pass','annual_n','franchise_status']],on='ticker',how='left',validate='one_to_one')
stocks.loc[stocks.reject_reason.eq('')&stocks.annual_gates_pass.isna(),'reject_reason']='MISSING_REVIEWED_ANNUAL_HISTORY'
stocks.loc[stocks.reject_reason.eq('')&~stocks.annual_gates_pass.fillna(False),'reject_reason']='ANNUAL_GATES_NOT_PASSED'
stocks.loc[stocks.reject_reason.eq('')&~stocks.current_liquidity_pass,'reject_reason']='LOW_CURRENT_SESSION_LIQUIDITY'
stocks.loc[stocks.reject_reason.str.startswith('MISSING_'),'data_status']='MISSING_DATA'
stocks.to_csv(P/'coverage_initial.csv',index=False)
c=stocks[stocks.reject_reason.isin(['','ANNUAL_GATES_NOT_PASSED'])&stocks.current_liquidity_pass].copy();c.to_csv(P/'fetch_candidates.csv',index=False)
print('LISTED_STOCKS',len(stocks),'CURRENT_SCOPE',len(scope),'ANNUAL_REVIEWED',len(d),'ANNUAL_PASS',int(d.annual_gates_pass.sum()),'LIQUID_CANDIDATES',len(c),flush=True)
print('CANDIDATES',','.join(c.ticker),flush=True)
print(stocks.reject_reason.value_counts().to_string(),flush=True)
print('LIQUID_NO_HISTORY',stocks.loc[stocks.reject_reason.eq('MISSING_REVIEWED_ANNUAL_HISTORY')&stocks.current_liquidity_pass,'ticker'].tolist(),flush=True)
