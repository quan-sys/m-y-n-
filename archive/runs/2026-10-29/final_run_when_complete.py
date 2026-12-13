"""Wait for all expected real responses, then build and check the completed result once."""
from pathlib import Path
import json,time,subprocess,sys
import pandas as pd
P=Path(__file__).resolve().parent
tickers=pd.read_csv(P/'fetch_candidates.csv').ticker.tolist()
expected={(t,op)for t in tickers for op in ['income_statement','balance_sheet','company','ohlcv']}
last=None
while True:
 manifest=json.loads((P/'current_input_manifest.json').read_text())
 records={(r['ticker'],r['operation']):r for r in manifest['records']}
 pending=expected-set(records)
 if len(pending)!=last:
  print('WAIT_FOR_FULL_SCOPE','pending_operations',len(pending),flush=True);last=len(pending)
 if not pending:break
 time.sleep(15)
for script,log in [('compute_annual_gates.py','annual_gate_run.log'),('audit_share_counts.py','share_count_audit.log'),('build_current_shortlist.py','build_final.log'),('finalize_outputs.py','finalize_final.log'),('check_run.py','checks_final.log'),('write_report.py','report_build.log')]:
 with open(P/log,'w')as out:
  result=subprocess.run([sys.executable,str(P/script)],stdout=out,stderr=subprocess.STDOUT)
 print(script,'EXIT',result.returncode,flush=True)
 if result.returncode:raise SystemExit(result.returncode)
print('FULL_RUN_BUILT_AND_CHECKED',flush=True)
