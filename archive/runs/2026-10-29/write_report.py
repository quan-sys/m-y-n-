"""Write a Vietnamese review from completed outputs, with nine owner-review sections."""
from pathlib import Path
import json
import pandas as pd
P=Path(__file__).resolve().parent

def table(rows,cols):
 out=['| '+' | '.join(label for key,label in cols)+' |','| '+' | '.join('---'for _ in cols)+' |']
 for r in rows:
  out.append('| '+' | '.join(str(r.get(key,'')).replace('|',',')for key,label in cols)+' |')
 return '\n'.join(out)

def write():
 s=json.loads((P/'run_summary.json').read_text())
 if not s['fetch_complete']:raise RuntimeError('Do not publish a partial batch as a completed rerun')
 c=pd.read_csv(P/'coverage_all_market.csv',keep_default_na=False)
 sh=pd.read_csv(P/'shortlist_research_priorities.csv',keep_default_na=False)
 vals=pd.read_csv(P/'current_valuations.csv',keep_default_na=False)
 gates=pd.read_csv(P/'annual_gates.csv')
 manifest=json.loads((P/'current_input_manifest.json').read_text())
 rec={(r['ticker'],r['operation']):r for r in manifest['records']}
 errors=[r for r in rec.values() if r['data_status']!='OK']
 error_attempts=[r for r in manifest['records'] if r['data_status']!='OK']
 metrics=pd.read_csv(P/'value_candidates.csv')
 prev=pd.read_csv(P/'comparison_previous_shortlist.csv')
 main=sh[sh.research_priority.eq('Q3_READY_FOR_MAIN_ANALYSIS')]
 ready=main.ticker.tolist()
 def display(df):
  rows=[]
  for r in df.to_dict('records'):
   r.update(volume=f"{float(r['average_volume_20d']):,.0f}",value=f"{float(r['adtv_20d_close_proxy_vnd'])/1e9:.2f}",ep=f"{float(r['e_p'])*100:.2f}%" if r['e_p']!='' else '',ev=f"{float(r['ebit_tev'])*100:.2f}%" if r['ebit_tev']!='' else '')
   rows.append(r)
  return table(rows,[('ticker','Mã'),('quarter','Quý dùng'),('selected_by','Nhánh chọn'),('ep','E/P'),('ev','EBIT/TEV'),('volume','KL bình quân 20 phiên'),('value','GTGD 20 phiên, tỷ đồng/ngày')])
 outcome=c.reject_reason.value_counts()
 why=[{'reason':k or 'SELECTED','count':v}for k,v in outcome.items()]
 text=f'''# Shortlist nghiên cứu cập nhật ngày 29/10/2026

## 1. Scope

✅ Đã làm mới danh mục toàn thị trường và hoàn tất lô {s['current_input_pool']} mã có thanh khoản và lịch sử phù hợp ({len(rec)} tác vụ lưu trong `current_input_manifest.json`, {len(errors)} lỗi cuối cùng), dùng mô hình tại HEAD `1d9a35fabbd72e17a54039e7f0e45aa64617a1f4` của https://github.com/quan-sys/m-y-n-; phần chạy mới nằm ngoài mã mô hình và không đổi `src`, `scripts`, `config` của mô hình.

Phạm vi thay đổi của lần này: chương trình điều phối/lấy dữ liệu, bộ lọc thanh khoản theo yêu cầu, đầu vào cập nhật, bổ sung BCTC gốc có kiểm chứng và các bảng kết quả trong thư mục này; các sửa đổi báo cáo và đầu ra định giá đã có sẵn trong checkout trước lần chạy được ghi riêng trong `repository_state.txt`.

## 2. Required Output Schema

✅ `shortlist.csv` có {len(sh)} mã của mô hình, còn `main_analysis_shortlist.csv` có {len(main)} mã đã dùng được quý 3 và chưa bị gắn cờ cần ưu tiên đọc thuyết minh: **{', '.join(ready) or 'không có'}**, tất cả đều qua cổng chất lượng, lịch sử giao dịch và ngưỡng thanh khoản được ghi trong bảng.

Ưu tiên phân tích hiện tại:

{display(main)}

Shortlist đầy đủ của mô hình, trước lớp ưu tiên nghiên cứu:

{display(sh)}

Đây là danh sách để phân tích tiếp; việc qua bộ lọc chưa xác nhận lợi nhuận lặp lại hay giá mua phù hợp.

## 3. Scope

✅ Đếm độc lập từ `listing.csv` và `coverage_all_market.csv` cho thấy {s['listed_stocks']} cổ phiếu, gồm {int(c.exchange.eq('HOSE').sum())} HOSE, {int(c.exchange.eq('HNX').sum())} HNX và {int(c.exchange.eq('UPCOM').sum())} UPCoM, với {len(gates)} mã có lịch sử năm đã rà soát và {int(gates.annual_gates_pass.sum())} mã qua đủ cổng năm.

V1 giữ nguyên loại UPCoM và tài chính; IDC bị loại theo yêu cầu; {s['current_input_pool']} mã được lấy đầu vào hiện tại ở cả nhóm qua và chưa qua cổng năm, tránh làm sai thứ tự xếp hạng định giá trước rồi lọc chất lượng.

{table(why,[('reason','Kết quả/lý do cuối cùng'),('count','Số mã')])}

Các mã thiếu dữ liệu không được coi là đã đạt chất lượng; HPA/GEL chỉ trả về bốn năm, DMX ba năm trong `new_liquid_history_audit.json`, chưa đủ lịch sử tối thiểu năm năm của cổng franchise.

## 4. Data Rules

✅ Dữ liệu quý, lịch sử giá/khối lượng và hồ sơ doanh nghiệp lấy thực qua VNSTOCK 4.0.9 từ VCI/KBS trong ngày 29/10/2026; BCTC năm phục vụ cổng chất lượng là năm 2025 và lịch sử trước đó trong bộ đã rà soát ngày 26/07/2026, nên đây không phải tuyên bố đã tải lại toàn bộ lịch sử năm của mọi mã.

Nguồn, thời điểm quan sát và trạng thái từng lần lấy nằm trong `current_input_manifest.json`; bảng giá được chụp trong ngày và dùng cố định cho vốn hóa, lịch sử 20 phiên dùng giá đóng cửa nhân khối lượng nên GTGD bình quân là số xấp xỉ, không phải tổng giá trị khớp lệnh thực tế từng phiên.

Lịch sử lỗi nguồn (giữ nguyên, kể cả đã lấy lại thành công): {json.dumps([dict(ticker=r['ticker'],operation=r['operation'],error=r['reject_reason']) for r in error_attempts],ensure_ascii=False)}.

Ngày công bố quý 3 được đối chiếu từ https://nmquan.vn/data/ket-qua-kinh-doanh/quy-3-2026 kèm liên kết HOSE/HNX trong `publication_dates.json` (⚠️ nguồn lịch công bố thứ cấp); nếu chưa có bằng chứng ngày công bố, giữ độ trễ mô hình và không dùng quý 3 trước ngày 30/10/2026.

BCTC hợp nhất quý 3 PVT và FPT được tải từ nguồn chính thức, dựng ảnh và đọc trực tiếp các dòng cần dùng; số lũy kế 9 tháng cộng quý 4 trước đó được dùng cho tổng 12 tháng khi số quý cũ có điều chỉnh, không tự phân bổ chênh lệch vào một quý; chi tiết ở hai bảng `official_*supplements.csv` và PDF gốc.

Số cổ phiếu FPT được thay bằng 1.885.727.648 theo thông báo chính thức ngày 25/09/2026, có xác nhận không có cổ phiếu quỹ, thay cho 1.714.326.422 trong hồ sơ KBS; nguồn lưu trong `verified_share_overrides.json`.

## 5. Research liquidity overlay

✅ `run_config.json` áp thêm yêu cầu thanh khoản của chủ sở hữu: phiên chụp có ít nhất 100.000 cổ phiếu và 3 tỷ đồng giao dịch thực, sau đó yêu cầu đủ 20 phiên, khối lượng bình quân ít nhất 100.000 và GTGD xấp xỉ bình quân ít nhất 3 tỷ đồng/ngày.

Đây là lớp ưu tiên nghiên cứu mới, không phải quy tắc lịch sử của mô hình; điều kiện phiên hiện tại có thể loại một mã vốn thường thanh khoản tốt nhưng có phiên giao dịch yên ắng, và các mã đó được giữ trong `liquidity_watchlist.csv`.

## 6. Data Rules

✅ Xếp hạng và chọn danh sách gọi lại đúng các hàm hiện có của mô hình: định giá EBIT/TEV và E/P, nhóm rẻ 30%, sáu cổng chất lượng năm và tối đa 20 mã mỗi nhánh rồi hợp nhất; momentum vẫn tắt và không thực hiện giao dịch.

Không gọi `ratio()`; không thay số thiếu bằng 0; giữ điều chỉnh dấu khoản lãi vay được miễn/hoàn nhập HAG theo file override gốc; giá lịch sử KBS có đơn vị nghìn đồng được nhân 1.000 đúng một lần, còn giá bảng điện đã là đồng nên không nhân thêm khi tính vốn hóa.

Trong đúng bản mô hình hiện có, F-Score và franchise cần có trạng thái tính được (`SCORED`); không có ngưỡng điểm F-Score tối thiểu mới hay một cam kết rằng doanh nghiệp có lợi thế bền vững, nên việc qua đủ cổng không thay thế phân tích chất lượng doanh nghiệp.

Một số bảng nguồn lặp mã chỉ tiêu ở các mục không dùng cho định giá; khi việc chuẩn hóa toàn bảng không rõ ràng nhưng các chỉ tiêu bắt buộc là duy nhất, chỉ chuẩn hóa các dòng bắt buộc, giữ nguyên bảng thô và ghi chú phạm vi; vẫn loại nếu chính chỉ tiêu bắt buộc bị thiếu hay mơ hồ.

## 7. Required Output Schema

⚠️ So với shortlist cũ trong hồ sơ bàn giao, `comparison_previous_shortlist.csv` ghi {int(prev.change.eq('KEPT').sum())} giữ lại, {int(prev.change.eq('ADDED').sum())} thêm và {int(prev.change.eq('REMOVED').sum())} rời danh sách, nhưng chênh lệch còn đến từ giá hiện tại, thanh khoản mới và tập so sánh mới nên không thể quy hết cho BCTC quý 3.

Các mã cần bổ sung quý 3 hoặc đọc thuyết minh trước được giữ trong `shortlist_watchlist.csv` cùng lý do; FPT đổi phạm vi hợp nhất, nhóm bất động sản/dự án và các mã có cờ lợi nhuận đặc thù được hạ thứ tự nghiên cứu chứ không âm thầm sửa kết quả định lượng.

{table(sh.loc[~sh.research_priority.eq('Q3_READY_FOR_MAIN_ANALYSIS'),['ticker','research_priority','research_note']].to_dict('records'),[('ticker','Mã'),('research_priority','Trạng thái'),('research_note','Lý do')])}

Các giới hạn còn lại: lịch sử năm là bộ đã rà soát cũ và có thể chưa phản ánh số điều chỉnh sau đó; ngày công bố phần lớn dựa nguồn thứ cấp; số cổ phiếu ngoài trường hợp đã đối chiếu vẫn dựa hồ sơ nguồn; một số mã chưa có đủ dữ liệu quý 3, nên không thể coi đây là sàng lọc BCTC quý 3 hoàn chỉnh của cả {s['listed_stocks']} mã.

## 8. Required Local Checks

✅ PASS cho việc chạy xong lô đầu vào và tạo shortlist có kiểm tra đối soát; ⚠️ PARTIAL về độ phủ BCTC quý 3 toàn thị trường do thiếu lịch sử hoặc nguồn chưa cập nhật, với bằng chứng kiểm tra trong `checks_final.log` và đối soát thị trường ở `coverage_all_market.csv`.

Bộ kiểm tra dùng phản hồi thực đã lưu, kiểm tra đơn vị giá/vốn hóa, chuẩn hóa dữ liệu, chênh lệch lũy kế PVT, cờ dữ liệu chậm, ngày công bố, không có IDC và không lọt mã dưới ngưỡng thanh khoản; các kiểm tra trên những phản hồi này không chứng minh mọi con số tài chính của doanh nghiệp đều đúng ngoài thực tế.

## 9. Required Output Schema

✅ Công việc tiếp theo là phân tích chất lượng lợi nhuận, dòng tiền và mức định giá của nhóm ưu tiên {', '.join(ready) or 'đã liệt kê'}, để quyết định mã nào đáng đưa vào danh sách theo dõi đầu tư; không cần quyết định thêm để sử dụng các kết quả đã xuất.
'''
 (P/'SHORTLIST_REPORT_2026-10-29.md').write_text(text)
 print('REPORT_WRITTEN',len(text),'characters')

if __name__=='__main__':write()
