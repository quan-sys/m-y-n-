from pathlib import Path
import json
import pandas as pd
P=Path(__file__).resolve().parent
m=json.loads((P/'current_input_manifest.json').read_text())
r={(x['ticker'],x['operation']):x for x in m['records']}
b=pd.read_csv(P/'price_board_all_full_columns.csv').set_index('symbol')
verified={x['ticker']:x for x in json.loads((P/'verified_share_overrides.json').read_text())}
rows=[]
for ticker,op in r:
 if op!='company' or r[ticker,op]['data_status']!='OK' or r.get((ticker,'balance_sheet'),{}).get('data_status')!='OK':continue
 company=pd.read_csv(P/r[ticker,op]['path']).iloc[0]
 raw=pd.read_csv(P/r[ticker,'balance_sheet']['path'])
 quarter=sorted([x for x in raw if x.startswith('202') and 'Q'in x],reverse=True)[0]
 def item(identifier):
  value=raw.loc[raw.item_id.eq(identifier),quarter]
  return float(value.iloc[0]) if len(value)==1 and pd.notna(value.iloc[0]) else None
 par=company.par_value;book=item('common_shares');treasury=item('treasury_shares')
 outstanding=r[ticker,op]['outstanding_shares'];listed=float(b.loc[ticker,'listed_shares'])
 flag='NO_LARGE_COUNT_DIFFERENCE_FOUND'
 if book is not None and par and book/par>outstanding*1.01 and treasury==0:flag='PROFILE_LESS_THAN_REPORTED_COMMON_SHARES_NO_TREASURY'
 elif abs(listed-outstanding)>outstanding*.01:flag='LISTED_VS_OUTSTANDING_DIFFERENCE_REQUIRES_REVIEW_NOT_AUTOMATIC_ERROR'
 corrected=verified.get(ticker,{})
 rows.append(dict(ticker=ticker,profile_outstanding=outstanding,board_listed=listed,bs_quarter=quarter,
  bs_common_capital=book,par_value=par,treasury_book_value=treasury,crosscheck_flag=flag,
  verified_override_applied=bool(corrected),used_outstanding=corrected.get('outstanding_shares',outstanding),
  verified_source=corrected.get('source',''),source='saved_real_KBS_company_and_board_VCI_balance_sheet',as_of='2026-10-29',data_status='OK'))
pd.DataFrame(rows).to_csv(P/'share_count_crosschecks.csv',index=False)
print('SHARE_COUNT_CROSSCHECK_ROWS',len(rows))
