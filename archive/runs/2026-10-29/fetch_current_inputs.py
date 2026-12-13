from __future__ import annotations
from concurrent.futures import ThreadPoolExecutor,as_completed
from datetime import datetime
from importlib.metadata import version
from pathlib import Path
import json,re,threading,time,warnings,fcntl
import pandas as pd
from vnstock import Finance,Quote,Company
P=Path(__file__).resolve().parent;OUT=P/'raw';OUT.mkdir(exist_ok=True)
MAN=P/'current_input_manifest.json';LOCK=threading.Lock();PACE=threading.Lock();last_start=0.;stop=threading.Event()
state=json.loads(MAN.read_text()) if MAN.exists() else {'source':'unmodified_vnstock_4.0.9_public_API','as_of':'2026-10-29','vnstock_version':version('vnstock'),'records':[]}
existing={(r['ticker'],r['operation']):r for r in state['records'] if r['data_status']=='OK'}
def save(r):
 with LOCK:
  state['records'].append(r)
  q=MAN.with_suffix('.tmp');q.write_text(json.dumps(state,ensure_ascii=False,indent=2,default=str));q.replace(MAN)
def paced():
 global last_start
 with PACE:
  delay=max(0.,6.-(time.monotonic()-last_start))
  if delay:time.sleep(delay)
  last_start=time.monotonic()
def work(ticker):
 folder=OUT/ticker;folder.mkdir(exist_ok=True)
 fin=None;summary=[]
 for op in ['income_statement','balance_sheet','company','ohlcv']:
  if stop.is_set():break
  if (ticker,op) in existing:summary.append(op+':CACHED');continue
  r={'ticker':ticker,'operation':op,'as_of':'2026-10-29','observed_at':datetime.now().astimezone().isoformat(),'source':'vnstock_VCI' if op in ['income_statement','balance_sheet'] else 'vnstock_KBS'}
  try:
   paced()
   with warnings.catch_warnings(record=True) as cw:
    if op in ['income_statement','balance_sheet']:
     # Previously captured actual responses from the same date may be reused.
     old=P.parent/'vnstock_repair'/'data'/ticker/(op+'.csv')
     if old.exists() and op=='income_statement':df=pd.read_csv(old);r['source']='vnstock_VCI_saved_real_response_2026-10-29'
     else:
      if fin is None:fin=Finance(source='VCI',symbol=ticker,period='quarter')
      df=getattr(fin,op)(period='quarter',lang='en',dropna=False)
    elif op=='company':df=Company(source='KBS',symbol=ticker).overview()
    else:df=Quote(source='KBS',symbol=ticker).history(start='2025-10-29',end='2026-10-29')
   if not isinstance(df,pd.DataFrame) or df.empty:raise ValueError('EMPTY_REAL_RESPONSE')
   r['warnings']=[str(w.message) for w in cw]
   if op in ['income_statement','balance_sheet']:
    if 'item_id' not in df:raise ValueError('FINANCIAL_SCHEMA_MISMATCH')
    periods=[str(c) for c in df if re.fullmatch(r'20\d\d-?Q[1-4]',str(c))]
    if not periods:raise ValueError('NO_QUARTER_COLUMNS')
    r.update(latest_quarter=max(periods),periods=periods,preserve_missing=True)
   elif op=='company':
    if 'outstanding_shares' not in df:raise ValueError('SHARE_COUNT_MISSING')
    match=df[df.symbol.astype(str).eq(ticker)]
    if len(match)!=1:raise ValueError('COMPANY_TICKER_MISMATCH')
    shares=pd.to_numeric(match.outstanding_shares,errors='coerce').iloc[0]
    if pd.isna(shares) or shares<=0:raise ValueError('INVALID_SHARE_COUNT')
    r.update(outstanding_shares=float(shares),provider_profile_as_of=str(match.iloc[0].get('as_of_date','')))
   else:
    if not {'time','close','volume'}.issubset(df):raise ValueError('PRICE_SCHEMA_MISMATCH')
    d=pd.to_datetime(df.time);df=df.assign(_date=d).sort_values('_date').drop(columns='_date')
    if d.duplicated().any():raise ValueError('DUPLICATE_SESSION')
    x=df.tail(20)
    r.update(latest_session=str(d.max().date()),sessions_12m=int((pd.to_numeric(df.volume,errors='coerce')>0).sum()),sessions_20d=len(x),average_volume_20d=float(x.volume.mean()),adtv_20d_close_proxy_vnd=float((x.close*x.volume*1000).mean()),last_close_vnd=float(df.close.iloc[-1]*1000),price_unit='THOUSAND_VND')
   dest=folder/(op+'.csv');df.to_csv(dest,index=False)
   r.update(data_status='OK',rows=len(df),path=str(dest.relative_to(P)),reject_reason='')
  except BaseException as e:
   if isinstance(e,(KeyboardInterrupt,SystemExit)):raise
   r.update(data_status='API_ERROR',reject_reason=type(e).__name__+': '+str(e));summary.append(op+':API_ERROR')
   # Respect the library's own rate/access stop; do not switch identities or remove limits.
   if any(x in type(e).__name__.lower() for x in ['ratelimit','accessdenied','challenge','circuitopen']):stop.set()
  save(r)
  if r['data_status']=='OK':summary.append(op+':OK')
 with LOCK:print(ticker,' '.join(summary),'COMPLETE_TICKERS',len({r['ticker'] for r in state['records'] if r['operation']=='ohlcv'}),'OK_CALLS',sum(r['data_status']=='OK' for r in state['records']),flush=True)
 return ticker
if __name__=='__main__':
 run_lock=open(P/'fetch.lock','w')
 fcntl.flock(run_lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
 tickers=pd.read_csv(P/'fetch_candidates.csv').ticker.tolist()
 print('FETCH_SCOPE',len(tickers),'WORKERS',6,'MIN_PUBLIC_CALL_START_INTERVAL_SECONDS',6,flush=True)
 with ThreadPoolExecutor(max_workers=6) as ex:
  futures=[ex.submit(work,t) for t in tickers]
  for future in as_completed(futures):future.result()
 print('FETCH_FINISHED','STOPPED_BY_SOURCE' if stop.is_set() else 'ALL_SCHEDULED_COMPLETED',flush=True)
