"""Fixture checks using saved real VCI/KBS responses; never calls live APIs."""
from pathlib import Path
from decimal import Decimal
import sys,json,unittest
import pandas as pd
P=Path(__file__).resolve().parent;R=P.parent/'screener_repo';sys.path.insert(0,str(R))
from scripts import build_sprint9_3_historical_valuation as h
from src.data.finance_client import normalize_financial_statement
from scripts import build_sprint9_4a_value_candidates as c

class RunChecks(unittest.TestCase):
 def test_listing_shape_and_counts_reconcile(self):
  listing=pd.read_csv(P/'listing.csv');stocks=listing[listing.type.eq('stock')]
  self.assertTrue(stocks.symbol.is_unique)
  coverage=pd.read_csv(P/'coverage_initial.csv')
  self.assertEqual(set(stocks.symbol),set(coverage.ticker))
  self.assertFalse(coverage[coverage.reject_reason.isna()].ticker.eq('IDC').any())
 def test_current_public_response_shapes(self):
  manifest=json.loads((P/'current_input_manifest.json').read_text())
  records={(r['ticker'],r['operation']):r for r in manifest['records'] if r['data_status']=='OK'}
  complete=[t for t in {x[0] for x in records} if all((t,op) in records for op in ['income_statement','balance_sheet','company','ohlcv'])]
  self.assertGreaterEqual(len(complete),3)
  # Stable real-response smoke fixtures; DBC's separate test covers the provider's ambiguous-ID shape.
  for t in ['HPG','PVT','VGC']:
   self.assertIn(t,complete)
   for op in ['income_statement','balance_sheet']:
    d=pd.read_csv(P/records[t,op]['path'])
    n=normalize_financial_statement(d,ticker=t,statement_type=op.upper(),company_type='NON_FINANCIAL',source='SAVED_REAL_FIXTURE',as_of='2026-10-29')
    self.assertFalse(n.empty)
    self.assertFalse(n.duplicated(['ticker','statement_type','report_period','item_id']).any())
   company=pd.read_csv(P/records[t,'company']['path'])
   self.assertEqual(company.symbol.tolist(),[t])
   self.assertGreater(float(company.outstanding_shares.iloc[0]),0)
 def test_price_unit_bridge_on_saved_real_history(self):
  # Saved real KBS HPG response: manually sum twenty close*volume products, then bridge thousand VND once.
  d=pd.read_csv(P/'raw/HPG/ohlcv.csv').sort_values('time').tail(20)
  native=sum(float(a)*float(b) for a,b in zip(d.close,d.volume))/20
  vnd=native*1000
  manifest=json.loads((P/'current_input_manifest.json').read_text())
  r=[r for r in manifest['records'] if r['ticker']=='HPG' and r['operation']=='ohlcv' and r['data_status']=='OK'][-1]
  self.assertAlmostEqual(r['adtv_20d_close_proxy_vnd'],vnd,delta=1)
  self.assertNotAlmostEqual(r['adtv_20d_close_proxy_vnd'],native,delta=1)
 def test_board_price_already_vnd_dedicated_capitalization_units(self):
  # Two actual source shapes: board VND, history thousand VND; multiply only history by 1000.
  board=pd.read_csv(P/'price_board_all.csv').set_index('symbol')
  company=pd.read_csv(P/'raw/PVT/company.csv').iloc[0]
  hist=pd.read_csv(P/'raw/PVT/ohlcv.csv').sort_values('time').iloc[-1]
  self.assertEqual(int(board.loc['PVT','close_price']),21300)
  self.assertEqual(int(company.outstanding_shares),516918938)
  self.assertEqual(int(board.loc['PVT','close_price'])*int(company.outstanding_shares),11010373379400)
  self.assertEqual(float(board.loc['PVT','close_price']),float(hist.close)*1000)
 def test_primary_pdf_supplement_consistency(self):
  d=pd.read_csv(P/'official_statement_supplements.csv')
  v=d[d.ticker.eq('PVT')].set_index('item_id').value.to_dict()
  self.assertEqual(v['net_accounting_profit_loss_before_tax'],613186002124)
  self.assertEqual(v['interest_expenses'],-116660952263)
  self.assertEqual(v['attributable_to_parent_company'],375130530320)
  # The latest PDF revises cumulative PBT/parent earnings versus the saved Q1/Q2 API.
  # Preserve the discrepancy; never manufacture a quarter to absorb it.
  q=pd.read_csv(P/'raw/PVT/income_statement.csv').set_index('item_id')
  previous_sum=int(q.loc['net_accounting_profit_loss_before_tax',['2026-Q1','2026-Q2']].sum())+v['net_accounting_profit_loss_before_tax']
  self.assertEqual(1979956281798-previous_sum,305261280)
  self.assertEqual(int(q.loc['interest_expenses',['2026-Q1','2026-Q2']].sum())+v['interest_expenses'],-345641490397)
  cumulative=pd.read_csv(P/'official_cumulative_supplements.csv')
  cv=cumulative[cumulative.ticker.eq('PVT')].set_index('item_id').value.to_dict()
  self.assertEqual(cv['net_accounting_profit_loss_before_tax']+int(q.loc['net_accounting_profit_loss_before_tax','2025-Q4']),2418168565939)
  self.assertEqual(cv['attributable_to_parent_company']+int(q.loc['attributable_to_parent_company','2025-Q4']),1538186266020)
  self.assertTrue((d.available_from<='2026-10-29').all())
 def test_committed_interest_income_override(self):
  # Explicit synthetic arithmetic fixture, not reported company data: 100 profit plus 10 cost minus 30 waived interest = 80.
  rows=pd.DataFrame([{'ticker':'HAG','quarter':'2026Q1','item_id':'interest_expenses','value':'30'},{'ticker':'HAG','quarter':'2025Q4','item_id':'interest_expenses','value':'-10'}])
  amount=h._sum_item(rows,['2026Q1','2025Q4'],'interest_expenses',absolute=True,interest_overrides=h.load_interest_overrides())
  self.assertEqual(Decimal('100')+amount,Decimal('80'))
 def test_real_dbc_required_items_without_unrelated_ambiguous_identifiers(self):
  raw=pd.read_csv(P/'raw/DBC/balance_sheet.csv')
  args=dict(ticker='DBC',statement_type='BALANCE_SHEET',company_type='NON_FINANCIAL',source='SAVED_REAL_VCI_RESPONSE',as_of='2026-10-29')
  self.assertTrue(normalize_financial_statement(raw,**args).empty)
  ids=['cash_and_cash_equivalents','short_term_borrowings','long_term_borrowings','minority_interests']
  required=raw[raw.item_id.isin(ids)]
  self.assertFalse(required.item_id.duplicated().any())
  normalized=normalize_financial_statement(required,**args)
  self.assertEqual(set(normalized.item_id),set(ids))
  self.assertEqual(len(normalized),16)
  self.assertEqual(int(normalized.loc[normalized.item_id.eq('cash_and_cash_equivalents')&normalized.report_period.eq('2026Q3'),'value'].iloc[0]),int(raw.loc[raw.item_id.eq('cash_and_cash_equivalents'),'2026-Q3'].iloc[0]))
 def test_q3_publication_date_not_in_future(self):
  dates=json.loads((P/'publication_dates.json').read_text())
  for t,d in dates.items():
   self.assertLessEqual(d['published_date'],'2026-10-29')
 def test_verified_fpt_share_count_replaces_lagging_profile(self):
  verified=json.loads((P/'verified_share_overrides.json').read_text())[0]
  profile=pd.read_csv(P/'raw/FPT/company.csv').iloc[0]
  board=pd.read_csv(P/'price_board_all_full_columns.csv').set_index('symbol')
  self.assertEqual(int(profile.outstanding_shares),1714326422)
  self.assertEqual(verified['outstanding_shares'],1885727648)
  self.assertEqual(int(board.loc['FPT','listed_shares']),verified['outstanding_shares'])
  values=pd.read_csv(P/'current_valuations.csv').set_index('ticker')
  if 'FPT'in values.index and values.loc['FPT','data_status']=='OK':
   self.assertEqual(int(values.loc['FPT','shares_outstanding']),1885727648)
   self.assertEqual(int(values.loc['FPT','market_cap_vnd']),99377847049600)
 def test_final_shortlist_only_when_complete(self):
  p=P/'run_summary.json'
  if not p.exists():self.skipTest('Final run is not complete yet')
  s=json.loads(p.read_text())
  if not s['fetch_complete']:self.skipTest('Final run is not complete yet')
  x=pd.read_csv(P/'shortlist.csv')
  self.assertNotIn('IDC',set(x.ticker))
  self.assertTrue(x.annual_gates_pass.all())
  self.assertTrue(x.liquidity_pass.all())
  self.assertTrue(x.eligibility_pass.all())
  self.assertTrue(x.ticker.is_unique)
  self.assertTrue(x.data_status.eq('OK').all())
  self.assertFalse(x.fundamental_freshness.eq('Q3_PUBLISHED_PROVIDER_LAG').any())
  cov=pd.read_csv(P/'coverage_all_market.csv',keep_default_na=False)
  self.assertEqual(len(cov),s['listed_stocks'])
  self.assertTrue(cov.loc[~cov.selected,'reject_reason'].ne('').all())
  self.assertEqual(set(cov.loc[cov.selected,'ticker']),set(x.ticker))

if __name__=='__main__':unittest.main(verbosity=2)
