from pathlib import Path
import subprocess,json,hashlib,zipfile
P=Path(__file__).resolve().parent;W=P.parent;R=W/'screener_repo'
s=json.loads((P/'run_summary.json').read_text())
if not s['fetch_complete']:raise RuntimeError('Refuse to package an unfinished batch')
checks=(P/'checks_final.log').read_text()
if '\nOK\n' not in checks or 'skipped=' in checks:raise RuntimeError('Final checks must pass without skips')
def git(*args):return subprocess.check_output(['git','-C',str(R),*args],text=True)
core_diff=git('diff','--','src','scripts','config','manual_inputs')
if core_diff:raise RuntimeError('Core model changed; review before delivery')
state='HEAD '+git('rev-parse','HEAD')+'origin/main '+git('rev-parse','origin/main')+'\nWorking state (pre-existing report/output changes):\n'+git('status','--short')+'\nDiff scope:\n'+git('diff','--stat')+'\nCore model diff (must be empty):\n'+core_diff
(P/'repository_state.txt').write_text(state)
readme='''# Shortlist toàn thị trường — 29/10/2026

Mở `full_market_2026-10-29/SHORTLIST_REPORT_2026-10-29.md` để đọc kết quả.
`main_analysis_shortlist.csv` là nhóm ưu tiên có quý 3; `shortlist.csv` là kết quả mô hình trước lớp ưu tiên nghiên cứu; `shortlist_watchlist.csv` có lý do cần chờ/đọc thuyết minh.
`coverage_all_market.csv` đối soát tất cả cổ phiếu đã quét, không hàm ý tất cả đều có đủ dữ liệu để tính mọi cổng.

Đầu vào thô thật và nguồn nằm trong `raw/` cùng `current_input_manifest.json`; không chứa khóa đăng nhập hay môi trường Python.
Mã mô hình tham chiếu được chép nguyên từ commit ghi trong environment_manifest, có cấu hình, override dấu lãi vay và lịch sử năm/quý cần thiết; đây không phải bản git đầy đủ.

Tái tính ngoại tuyến sau khi giải nén, với Python/pandas theo environment_manifest:

    python full_market_2026-10-29/compute_annual_gates.py
    python full_market_2026-10-29/audit_share_counts.py
    python full_market_2026-10-29/build_current_shortlist.py
    python full_market_2026-10-29/finalize_outputs.py
    python full_market_2026-10-29/check_run.py
    python full_market_2026-10-29/write_report.py

Không chạy fetch_current_inputs.py để tái tính từ dữ liệu đã lưu; chương trình đó dành cho truy xuất mạng, với giới hạn thư viện gốc được giữ nguyên.
Mọi tệp trong gói (trừ chính bảng băm) có SHA-256 trong FILE_HASHES.json.
'''
(P/'README.md').write_text(readme)
files={}
for f in P.rglob('*'):
 if not f.is_file() or '__pycache__'in f.parts or f.suffix in ['.png','.lock','.tmp'] or f.name.startswith(('partial_','check_partial')) or f.name in ['FILE_HASHES.json']:continue
 if f.suffix=='.html':continue
 files[f.relative_to(W).as_posix()]=f
for sub in ['src','scripts','config','manual_inputs']:
 for f in (R/sub).rglob('*'):
  if f.is_file() and '__pycache__'not in f.parts:files[f.relative_to(W).as_posix()]=f
for rel in ['AGENTS.md','PLAN_quant_screener_myn.md','requirements.txt','LICENSE','LICENSE.md',
 'data/fundamentals/annual_pit/2026-07-26/annual_items_point_in_time.csv.gz',
 'data/fundamentals/quarterly_pit/2026-07-26/quarterly_items_point_in_time.csv.gz']:
 f=R/rel
 if f.exists():files[f.relative_to(W).as_posix()]=f
old=next((W/'migration').rglob('shortlist_q2_2026.csv'));files[old.relative_to(W).as_posix()]=old
hashes={name:hashlib.sha256(f.read_bytes()).hexdigest() for name,f in sorted(files.items())}
(P/'FILE_HASHES.json').write_text(json.dumps(hashes,indent=2))
files['full_market_2026-10-29/FILE_HASHES.json']=P/'FILE_HASHES.json'
dest=W/'FULL_MARKET_SHORTLIST_2026-10-29.zip'
with zipfile.ZipFile(dest,'w',zipfile.ZIP_DEFLATED,compresslevel=6)as archive:
 for name,f in sorted(files.items()):archive.write(f,name)
with zipfile.ZipFile(dest)as archive:
 bad=archive.testzip()
 if bad:raise RuntimeError('ZIP CRC failure: '+bad)
print('DELIVERABLE',dest,'FILES',len(files),'BYTES',dest.stat().st_size)
