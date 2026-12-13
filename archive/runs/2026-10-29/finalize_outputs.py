"""Reconcile every listed stock and add explicit research priorities, without changing ranks."""
from pathlib import Path
import json
import pandas as pd
P=Path(__file__).resolve().parent
ASOF='2026-10-29'

def finalize():
 summary=json.loads((P/'run_summary.json').read_text())
 if not summary['fetch_complete']:raise RuntimeError('Finalization requires the completed full input pool')
 cov=pd.read_csv(P/'coverage_initial.csv',keep_default_na=False)
 vals=pd.read_csv(P/'current_valuations.csv',keep_default_na=False)
 ranks=pd.read_csv(P/'value_candidates.csv',keep_default_na=False)
 short=pd.read_csv(P/'shortlist.csv',keep_default_na=False)
 selected=set(short.ticker)
 cheap=set(ranks.loc[ranks.in_cheap_set.astype(str).str.lower().eq('true'),'ticker'])
 value_map=vals.set_index('ticker').to_dict('index')
 rows=[]
 yes=lambda v:str(v).lower()=='true'
 for row in cov.to_dict('records'):
  ticker=row['ticker'];reason=row['reject_reason'];status='EXCLUDED'
  # Exchange, industry and owner exclusions precede the practical liquidity overlay.
  structural=reason in ['UPCOM_EXCLUDED_V1','FINANCIAL_SECTOR_EXCLUDED','MISSING_INDUSTRY','IDC_EXCLUDED_BY_USER']
  v=value_map.get(ticker,{})
  if not structural:
   if not yes(row['current_liquidity_pass']):reason='LOW_CURRENT_SESSION_LIQUIDITY'
   elif not v:reason='MISSING_REVIEWED_ANNUAL_HISTORY';status='MISSING_DATA'
   elif v['data_status']!='OK':reason=v['reject_reason'];status=v['data_status']
   elif not yes(v['liquidity_pass']):reason='LOW_20D_LIQUIDITY_OR_STALE_QUOTE'
   elif ticker not in cheap:reason='OUTSIDE_CHEAP_30_PERCENT_OR_INVALID_VALUATION'
   elif not yes(row['annual_gates_pass']):reason='ANNUAL_GATES_NOT_PASSED'
   elif not yes(v['eligibility_pass']):reason='TRADING_HISTORY_INELIGIBLE:'+v['eligibility_reason']
   elif ticker not in selected:reason='BELOW_TOP_20_PER_METRIC'
   else:reason='';status='SELECTED'
  row.update(initial_reject_reason=row['reject_reason'],reject_reason=reason,data_status=status,
   refreshed_current_inputs=ticker in value_map,in_cheap_set_either_metric=ticker in cheap,
   selected=ticker in selected,quarter_used=v.get('quarter',''),
   fundamental_freshness=v.get('fundamental_freshness',''),
   average_volume_20d=v.get('average_volume_20d',''),
   adtv_20d_close_proxy_vnd=v.get('adtv_20d_close_proxy_vnd',''),
   valuation_source=v.get('source',''),valuation_data_status=v.get('data_status',''))
  rows.append(row)
 all_rows=pd.DataFrame(rows)
 assert len(all_rows)==1518 and all_rows.ticker.is_unique
 assert all_rows.loc[~all_rows.selected,'reject_reason'].ne('').all()
 all_rows.to_csv(P/'coverage_all_market.csv',index=False)
 notes={
  'FPT':'Thay đổi phạm vi hợp nhất FPT Telecom trong năm 2026: cần so sánh lợi nhuận trên cùng phạm vi; đã sửa số cổ phiếu theo công bố tăng vốn tháng 9.',
  'PNJ':'Đã có cập nhật hoạt động quý 3 nhưng chưa lấy đủ BCTC quý 3; cần kiểm tra dự phòng mua lại và lợi nhuận lặp lại trước khi dùng định giá từ quý 2.',
  'HAG':'Khoản lãi vay được miễn/hoàn nhập: đã áp dụng dấu theo override gốc; cần đọc thuyết minh lợi nhuận lặp lại.',
  'HHS':'Cần tách lợi nhuận đầu tư/liên kết và giao dịch nội bộ trước khi xem là lợi nhuận lặp lại.',
  'DPR':'Cần tách thu nhập đất/đền bù và lợi nhuận cao su trước khi kết luận lợi nhuận lặp lại.',
  'PHR':'Cần tách thu nhập đất/đền bù và lợi nhuận cao su trước khi kết luận lợi nhuận lặp lại.',
  'VCG':'Doanh nghiệp dự án; cần rà soát ghi nhận doanh thu và các khoản bất thường trong thuyết minh.',
  'HDC':'Doanh nghiệp dự án; cần rà soát ghi nhận doanh thu và các khoản bất thường trong thuyết minh.'}
 groups=[];reasons=[]
 for row in short.to_dict('records'):
  ticker=row['ticker'];note=notes.get(ticker,'')
  if row.get('icb2')=='Bất động sản':note=note or 'Doanh nghiệp bất động sản; cần đọc thuyết minh dự án và chất lượng lợi nhuận.'
  if note:group='REVIEW_NOTES_BEFORE_MAIN_ANALYSIS'
  elif yes(row.get('q3_2026_used')):group='Q3_READY_FOR_MAIN_ANALYSIS'
  else:group='WAIT_FOR_VERIFIED_Q3_UPDATE';note='Chỉ dùng được quý 2 tại lần lấy dữ liệu này; chưa xác minh được BCTC quý 3 dùng đủ chỉ tiêu.'
  groups.append(group);reasons.append(note)
 short['research_priority']=groups;short['research_note']=reasons
 short.to_csv(P/'shortlist_research_priorities.csv',index=False)
 short[short.research_priority.eq('Q3_READY_FOR_MAIN_ANALYSIS')].to_csv(P/'main_analysis_shortlist.csv',index=False)
 short[~short.research_priority.eq('Q3_READY_FOR_MAIN_ANALYSIS')].to_csv(P/'shortlist_watchlist.csv',index=False)
 all_rows[all_rows.reject_reason.str.startswith('LOW_')].to_csv(P/'liquidity_watchlist.csv',index=False)
 vals[vals.data_status.ne('OK')].to_csv(P/'missing_or_stale_data.csv',index=False)
 old_path=next((P.parent/'migration').rglob('shortlist_q2_2026.csv'))
 old=pd.read_csv(old_path)
 diff=[]
 for ticker in sorted(set(old.ticker)|selected):
  outcome=all_rows[all_rows.ticker.eq(ticker)]
  diff.append(dict(ticker=ticker,in_previous_shortlist=ticker in set(old.ticker),in_current_shortlist=ticker in selected,
   change='KEPT' if ticker in selected and ticker in set(old.ticker) else ('ADDED' if ticker in selected else 'REMOVED'),
   current_reason='' if ticker in selected else (outcome.reject_reason.iloc[0] if len(outcome) else 'NOT_IN_CURRENT_LISTING'),
   source='previous_handoff_shortlist_vs_current_model_output',as_of=ASOF,data_status='OK'))
 pd.DataFrame(diff).to_csv(P/'comparison_previous_shortlist.csv',index=False)
 summary.update(final_outcomes=all_rows.data_status.value_counts().to_dict(),
   reject_reason_counts=all_rows.reject_reason.value_counts().to_dict(),
   research_priority_counts=short.research_priority.value_counts().to_dict(),
   main_analysis_tickers=short.loc[short.research_priority.eq('Q3_READY_FOR_MAIN_ANALYSIS'),'ticker'].tolist(),
   latest_quarter_counts=short.quarter.value_counts().to_dict())
 (P/'run_summary.json').write_text(json.dumps(summary,ensure_ascii=False,indent=2))
 print(json.dumps(summary,ensure_ascii=False,indent=2))
 return all_rows,short

if __name__=='__main__':finalize()
