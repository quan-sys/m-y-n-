# Shortlist nghiên cứu cập nhật ngày 29/10/2026

## 1. Scope

✅ Đã làm mới danh mục toàn thị trường và hoàn tất lô 128 mã có thanh khoản và lịch sử phù hợp (512 tác vụ lưu trong `current_input_manifest.json`, 0 lỗi cuối cùng), dùng mô hình tại HEAD `1d9a35fabbd72e17a54039e7f0e45aa64617a1f4` của https://github.com/quan-sys/m-y-n-; phần chạy mới nằm ngoài mã mô hình và không đổi `src`, `scripts`, `config` của mô hình.

Phạm vi thay đổi của lần này: chương trình điều phối/lấy dữ liệu, bộ lọc thanh khoản theo yêu cầu, đầu vào cập nhật, bổ sung BCTC gốc có kiểm chứng và các bảng kết quả trong thư mục này; các sửa đổi báo cáo và đầu ra định giá đã có sẵn trong checkout trước lần chạy được ghi riêng trong `repository_state.txt`.

## 2. Required Output Schema

✅ `shortlist.csv` có 28 mã của mô hình, còn `main_analysis_shortlist.csv` có 11 mã đã dùng được quý 3 và chưa bị gắn cờ cần ưu tiên đọc thuyết minh: **VTO, PAN, TV2, PVP, AAA, TNG, HAH, ANV, CSV, DBC, PVT**, tất cả đều qua cổng chất lượng, lịch sử giao dịch và ngưỡng thanh khoản được ghi trong bảng.

Ưu tiên phân tích hiện tại:

| Mã | Quý dùng | Nhánh chọn | E/P | EBIT/TEV | KL bình quân 20 phiên | GTGD 20 phiên, tỷ đồng/ngày |
| --- | --- | --- | --- | --- | --- | --- |
| VTO | 2026Q3 | e_p,ebit_tev | 19.86% | 42.09% | 761,200 | 8.69 |
| PAN | 2026Q3 | e_p,ebit_tev | 28.10% | 19.78% | 1,045,210 | 19.22 |
| TV2 | 2026Q3 | ebit_tev | 11.24% | 27.11% | 200,245 | 5.30 |
| PVP | 2026Q3 | e_p,ebit_tev | 16.55% | 24.44% | 1,548,635 | 34.40 |
| AAA | 2026Q3 | e_p | 20.36% | 14.88% | 1,187,275 | 8.50 |
| TNG | 2026Q3 | e_p | 19.39% | 12.94% | 1,253,735 | 23.32 |
| HAH | 2026Q3 | e_p,ebit_tev | 13.90% | 17.19% | 852,175 | 42.78 |
| ANV | 2026Q3 | e_p,ebit_tev | 17.52% | 16.06% | 1,597,870 | 27.63 |
| CSV | 2026Q3 | ebit_tev | 11.44% | 15.36% | 708,995 | 16.35 |
| DBC | 2026Q3 | e_p | 14.86% | 11.06% | 1,804,490 | 28.42 |
| PVT | 2026Q3 | e_p,ebit_tev | 13.97% | 15.21% | 7,778,745 | 184.90 |

Shortlist đầy đủ của mô hình, trước lớp ưu tiên nghiên cứu:

| Mã | Quý dùng | Nhánh chọn | E/P | EBIT/TEV | KL bình quân 20 phiên | GTGD 20 phiên, tỷ đồng/ngày |
| --- | --- | --- | --- | --- | --- | --- |
| VTO | 2026Q3 | e_p,ebit_tev | 19.86% | 42.09% | 761,200 | 8.69 |
| PNJ | 2026Q2 | e_p,ebit_tev | 29.74% | 27.33% | 16,902,015 | 332.20 |
| PAN | 2026Q3 | e_p,ebit_tev | 28.10% | 19.78% | 1,045,210 | 19.22 |
| TV2 | 2026Q3 | ebit_tev | 11.24% | 27.11% | 200,245 | 5.30 |
| PVS | 2026Q2 | ebit_tev | 11.25% | 25.58% | 2,904,305 | 94.85 |
| PVP | 2026Q3 | e_p,ebit_tev | 16.55% | 24.44% | 1,548,635 | 34.40 |
| DXP | 2026Q2 | e_p,ebit_tev | 21.52% | 18.10% | 568,915 | 8.63 |
| VGS | 2026Q2 | e_p | 20.57% | 14.52% | 374,790 | 6.54 |
| AAA | 2026Q3 | e_p | 20.36% | 14.88% | 1,187,275 | 8.50 |
| TNG | 2026Q3 | e_p | 19.39% | 12.94% | 1,253,735 | 23.32 |
| HAG | 2026Q2 | e_p,ebit_tev | 18.10% | 16.12% | 2,188,235 | 31.79 |
| DGC | 2026Q2 | e_p,ebit_tev | 16.82% | 17.76% | 427,995 | 14.29 |
| HAH | 2026Q3 | e_p,ebit_tev | 13.90% | 17.19% | 852,175 | 42.78 |
| ANV | 2026Q3 | e_p,ebit_tev | 17.52% | 16.06% | 1,597,870 | 27.63 |
| NVL | 2026Q2 | e_p | 16.96% | 5.58% | 24,119,065 | 257.08 |
| VHM | 2026Q2 | e_p,ebit_tev | 15.67% | 16.55% | 7,845,585 | 495.59 |
| POW | 2026Q2 | e_p | 15.65% | 12.38% | 4,999,495 | 62.40 |
| DPR | 2026Q3 | ebit_tev | 12.43% | 15.78% | 439,310 | 16.63 |
| MSH | 2026Q2 | e_p,ebit_tev | 15.51% | 15.19% | 164,930 | 5.50 |
| DHC | 2026Q2 | ebit_tev | 13.79% | 15.47% | 459,120 | 17.29 |
| HDG | 2026Q2 | e_p | 15.02% | 12.95% | 775,980 | 11.65 |
| PC1 | 2026Q2 | e_p | 14.90% | 12.70% | 908,520 | 17.34 |
| CSV | 2026Q3 | ebit_tev | 11.44% | 15.36% | 708,995 | 16.35 |
| DBC | 2026Q3 | e_p | 14.86% | 11.06% | 1,804,490 | 28.42 |
| VHC | 2026Q2 | ebit_tev | 13.46% | 15.26% | 304,695 | 15.73 |
| PVT | 2026Q3 | e_p,ebit_tev | 13.97% | 15.21% | 7,778,745 | 184.90 |
| TCM | 2026Q2 | ebit_tev | 11.88% | 14.99% | 800,130 | 12.23 |
| PHR | 2026Q2 | ebit_tev | 11.91% | 14.95% | 390,605 | 12.79 |

Đây là danh sách để phân tích tiếp; việc qua bộ lọc chưa xác nhận lợi nhuận lặp lại hay giá mua phù hợp.

## 3. Scope

✅ Đếm độc lập từ `listing.csv` và `coverage_all_market.csv` cho thấy 1518 cổ phiếu, gồm 407 HOSE, 299 HNX và 812 UPCoM, với 241 mã có lịch sử năm đã rà soát và 144 mã qua đủ cổng năm.

V1 giữ nguyên loại UPCoM và tài chính; IDC bị loại theo yêu cầu; 128 mã được lấy đầu vào hiện tại ở cả nhóm qua và chưa qua cổng năm, tránh làm sai thứ tự xếp hạng định giá trước rồi lọc chất lượng.

| Kết quả/lý do cuối cùng | Số mã |
| --- | --- |
| UPCOM_EXCLUDED_V1 | 812 |
| LOW_CURRENT_SESSION_LIQUIDITY | 507 |
| FINANCIAL_SECTOR_EXCLUDED | 67 |
| OUTSIDE_CHEAP_30_PERCENT_OR_INVALID_VALUATION | 66 |
| SELECTED | 28 |
| ANNUAL_GATES_NOT_PASSED | 11 |
| LOW_20D_LIQUIDITY_OR_STALE_QUOTE | 10 |
| Q3_PUBLISHED_BUT_REQUIRED_CURRENT_STATEMENT_ITEMS_UNAVAILABLE | 9 |
| BELOW_TOP_20_PER_METRIC | 4 |
| MISSING_REVIEWED_ANNUAL_HISTORY | 3 |
| IDC_EXCLUDED_BY_USER | 1 |

Các mã thiếu dữ liệu không được coi là đã đạt chất lượng; HPA/GEL chỉ trả về bốn năm, DMX ba năm trong `new_liquid_history_audit.json`, chưa đủ lịch sử tối thiểu năm năm của cổng franchise.

## 4. Data Rules

✅ Dữ liệu quý, lịch sử giá/khối lượng và hồ sơ doanh nghiệp lấy thực qua VNSTOCK 4.0.9 từ VCI/KBS trong ngày 29/10/2026; BCTC năm phục vụ cổng chất lượng là năm 2025 và lịch sử trước đó trong bộ đã rà soát ngày 26/07/2026, nên đây không phải tuyên bố đã tải lại toàn bộ lịch sử năm của mọi mã.

Nguồn, thời điểm quan sát và trạng thái từng lần lấy nằm trong `current_input_manifest.json`; bảng giá được chụp trong ngày và dùng cố định cho vốn hóa, lịch sử 20 phiên dùng giá đóng cửa nhân khối lượng nên GTGD bình quân là số xấp xỉ, không phải tổng giá trị khớp lệnh thực tế từng phiên.

Lịch sử lỗi nguồn (giữ nguyên, kể cả đã lấy lại thành công): [{"ticker": "FIT", "operation": "income_statement", "error": "ConnectionError: Failed to fetch data: 503 - Service Unavailable"}].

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

⚠️ So với shortlist cũ trong hồ sơ bàn giao, `comparison_previous_shortlist.csv` ghi 7 giữ lại, 21 thêm và 19 rời danh sách, nhưng chênh lệch còn đến từ giá hiện tại, thanh khoản mới và tập so sánh mới nên không thể quy hết cho BCTC quý 3.

Các mã cần bổ sung quý 3 hoặc đọc thuyết minh trước được giữ trong `shortlist_watchlist.csv` cùng lý do; FPT đổi phạm vi hợp nhất, nhóm bất động sản/dự án và các mã có cờ lợi nhuận đặc thù được hạ thứ tự nghiên cứu chứ không âm thầm sửa kết quả định lượng.

| Mã | Trạng thái | Lý do |
| --- | --- | --- |
| PNJ | REVIEW_NOTES_BEFORE_MAIN_ANALYSIS | Đã có cập nhật hoạt động quý 3 nhưng chưa lấy đủ BCTC quý 3; cần kiểm tra dự phòng mua lại và lợi nhuận lặp lại trước khi dùng định giá từ quý 2. |
| PVS | WAIT_FOR_VERIFIED_Q3_UPDATE | Chỉ dùng được quý 2 tại lần lấy dữ liệu này; chưa xác minh được BCTC quý 3 dùng đủ chỉ tiêu. |
| DXP | WAIT_FOR_VERIFIED_Q3_UPDATE | Chỉ dùng được quý 2 tại lần lấy dữ liệu này; chưa xác minh được BCTC quý 3 dùng đủ chỉ tiêu. |
| VGS | WAIT_FOR_VERIFIED_Q3_UPDATE | Chỉ dùng được quý 2 tại lần lấy dữ liệu này; chưa xác minh được BCTC quý 3 dùng đủ chỉ tiêu. |
| HAG | REVIEW_NOTES_BEFORE_MAIN_ANALYSIS | Khoản lãi vay được miễn/hoàn nhập: đã áp dụng dấu theo override gốc; cần đọc thuyết minh lợi nhuận lặp lại. |
| DGC | WAIT_FOR_VERIFIED_Q3_UPDATE | Chỉ dùng được quý 2 tại lần lấy dữ liệu này; chưa xác minh được BCTC quý 3 dùng đủ chỉ tiêu. |
| NVL | REVIEW_NOTES_BEFORE_MAIN_ANALYSIS | Doanh nghiệp bất động sản; cần đọc thuyết minh dự án và chất lượng lợi nhuận. |
| VHM | REVIEW_NOTES_BEFORE_MAIN_ANALYSIS | Doanh nghiệp bất động sản; cần đọc thuyết minh dự án và chất lượng lợi nhuận. |
| POW | WAIT_FOR_VERIFIED_Q3_UPDATE | Chỉ dùng được quý 2 tại lần lấy dữ liệu này; chưa xác minh được BCTC quý 3 dùng đủ chỉ tiêu. |
| DPR | REVIEW_NOTES_BEFORE_MAIN_ANALYSIS | Cần tách thu nhập đất/đền bù và lợi nhuận cao su trước khi kết luận lợi nhuận lặp lại. |
| MSH | WAIT_FOR_VERIFIED_Q3_UPDATE | Chỉ dùng được quý 2 tại lần lấy dữ liệu này; chưa xác minh được BCTC quý 3 dùng đủ chỉ tiêu. |
| DHC | WAIT_FOR_VERIFIED_Q3_UPDATE | Chỉ dùng được quý 2 tại lần lấy dữ liệu này; chưa xác minh được BCTC quý 3 dùng đủ chỉ tiêu. |
| HDG | WAIT_FOR_VERIFIED_Q3_UPDATE | Chỉ dùng được quý 2 tại lần lấy dữ liệu này; chưa xác minh được BCTC quý 3 dùng đủ chỉ tiêu. |
| PC1 | WAIT_FOR_VERIFIED_Q3_UPDATE | Chỉ dùng được quý 2 tại lần lấy dữ liệu này; chưa xác minh được BCTC quý 3 dùng đủ chỉ tiêu. |
| VHC | WAIT_FOR_VERIFIED_Q3_UPDATE | Chỉ dùng được quý 2 tại lần lấy dữ liệu này; chưa xác minh được BCTC quý 3 dùng đủ chỉ tiêu. |
| TCM | WAIT_FOR_VERIFIED_Q3_UPDATE | Chỉ dùng được quý 2 tại lần lấy dữ liệu này; chưa xác minh được BCTC quý 3 dùng đủ chỉ tiêu. |
| PHR | REVIEW_NOTES_BEFORE_MAIN_ANALYSIS | Cần tách thu nhập đất/đền bù và lợi nhuận cao su trước khi kết luận lợi nhuận lặp lại. |

Các giới hạn còn lại: lịch sử năm là bộ đã rà soát cũ và có thể chưa phản ánh số điều chỉnh sau đó; ngày công bố phần lớn dựa nguồn thứ cấp; số cổ phiếu ngoài trường hợp đã đối chiếu vẫn dựa hồ sơ nguồn; một số mã chưa có đủ dữ liệu quý 3, nên không thể coi đây là sàng lọc BCTC quý 3 hoàn chỉnh của cả 1518 mã.

## 8. Required Local Checks

✅ PASS cho việc chạy xong lô đầu vào và tạo shortlist có kiểm tra đối soát; ⚠️ PARTIAL về độ phủ BCTC quý 3 toàn thị trường do thiếu lịch sử hoặc nguồn chưa cập nhật, với bằng chứng kiểm tra trong `checks_final.log` và đối soát thị trường ở `coverage_all_market.csv`.

Bộ kiểm tra dùng phản hồi thực đã lưu, kiểm tra đơn vị giá/vốn hóa, chuẩn hóa dữ liệu, chênh lệch lũy kế PVT, cờ dữ liệu chậm, ngày công bố, không có IDC và không lọt mã dưới ngưỡng thanh khoản; các kiểm tra trên những phản hồi này không chứng minh mọi con số tài chính của doanh nghiệp đều đúng ngoài thực tế.

## 9. Required Output Schema

✅ Công việc tiếp theo là phân tích chất lượng lợi nhuận, dòng tiền và mức định giá của nhóm ưu tiên VTO, PAN, TV2, PVP, AAA, TNG, HAH, ANV, CSV, DBC, PVT, để quyết định mã nào đáng đưa vào danh sách theo dõi đầu tư; không cần quyết định thêm để sử dụng các kết quả đã xuất.
