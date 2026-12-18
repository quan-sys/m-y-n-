# SPEC SCREENER V4: Tín hiệu quay đầu và hành vi giá

Trạng thái: **BẢN NHÁP, CHỜ CHỦ DỰ ÁN DUYỆT**. Chưa có dòng code nào.
Ngày: 18/12/2026. Gốc: nhánh `spec/screener-v3-chu-ky` (bộ lọc V3, PR #52).

## 0. Giải thích ngắn bằng tiếng Việt đời thường

**Vấn đề.** BCTC là chỉ báo trễ: quý 3 phải đến cuối tháng 10 mới công bố, trong khi thị trường nhìn trước 6–12 tháng.
Nhưng lần chạy V3 ngày 13/12 cho thấy bộ lọc **không** nhặt mã đã tăng nóng. Ngược lại, 21/25 mã đang giảm giá trong 12 tháng
(trung vị khoảng −19%; PNJ −80%, TIG −68%, DGC −53%) ⚠️ (số liệu từ lần chạy trên máy chủ dự án).
Rủi ro thật vì vậy là **bắt dao rơi**: mua đúng mã mà thị trường đang chê vì một lý do mình chưa biết.

**Ý tưởng.** Không ai biết trước tương lai, nhưng có thể phân biệt hai loại mã rẻ: "tệ và đang tệ hơn" với "tệ nhưng đang bớt tệ".
Loại thứ hai thường là điểm bắt đầu của một chu kỳ hồi phục. Spec này thêm 4 thứ, đều dùng dữ liệu đã có (BCTC 35 quý, giá 1 năm):
1. **Tín hiệu quay đầu:** biên lợi nhuận gộp và lợi nhuận quý đã cải thiện so với cùng kỳ năm trước bao nhiêu quý liên tiếp.
2. **Danh sách "chu kỳ ở đáy"** (`chu_ky_o_day.csv`), tức cách lọc đảo ngược: lợi nhuận hiện tại thấp hơn bình quân 5 năm nhưng vẫn rẻ
   theo lợi nhuận bình quân. Danh sách xếp theo tín hiệu quay đầu.
3. **Hành vi giá:** giá đã tăng hay giảm bao nhiêu trong 12 tháng, đang ở đâu trong biên độ 52 tuần, đã đứng trên đường trung bình
   50 và 200 phiên chưa, kèm nhãn "giá đã ngừng giảm", "giá đã chạy" hoặc "dao rơi".
4. **Tăng trưởng quý:** lợi nhuận quý gần nhất và lợi nhuận 4 quý so với cùng kỳ.

**Ví dụ.** HSG ngày 13/12 có lợi nhuận 4 quý chỉ bằng 0,6 lần bình quân, biên gộp đang ở đáy. Nếu 2 quý gần nhất có biên gộp cao hơn
cùng kỳ và giá đã đứng trên đường trung bình 200 phiên, HSG sẽ đứng đầu `chu_ky_o_day.csv` với nhãn "đang quay đầu". Còn nếu biên
vẫn đang giảm và giá vẫn thủng đáy, mã đó vẫn nằm trong danh sách nhưng ghi rõ "chưa có dấu hiệu quay đầu".

**Không làm.** Không đổi danh sách chính V3: mặc định các tín hiệu mới chỉ để thông tin (xem mục 6, câu 1). Không thêm thư viện.
Không dùng dữ liệu ngoài BCTC và giá (mục 6, câu 3). Không kiểm chứng quá khứ trong spec này (mục 6, câu 4).

**Rủi ro.** ⚠️ Quay đầu trong 2 quý vẫn có thể chỉ là nhiễu. ⚠️ Lọc theo giá (động lượng) có bằng chứng lẫn lộn ở Việt Nam,
và AGENTS.md mục 6 đặt momentum mặc định là TẮT. Vì vậy các nhãn giá chỉ để hiển thị, không dùng để loại mã.
Danh sách vẫn chỉ là điểm bắt đầu nghiên cứu, không phải khuyến nghị mua.

## 1. Scope

### 1A. Tín hiệu quay đầu (theo quý, chỉ dùng quý đã qua `available_from`)
- `bien_gop_q` = lợi nhuận gộp ÷ doanh thu thuần của từng quý. Bỏ các quý có doanh thu ≤ 0.
- `so_quy_bien_cai_thien` = số quý **liên tiếp gần nhất** có `bien_gop_q` > biên gộp cùng quý năm trước + `TURN_MARGIN_MIN_POINTS`
  (mặc định 0,5 điểm %). Tối đa 4.
- `so_quy_ln_cai_thien` = số quý liên tiếp gần nhất có LN công ty mẹ của quý > LN cùng quý năm trước. Nếu cùng kỳ bị lỗ thì tính
  là cải thiện khi lỗ ít hơn hoặc có lãi.
- Gắn nhãn `QUAY_DAU` khi cả hai số đếm ≥ `TURN_MIN_QUARTERS` (mặc định 2). Gắn nhãn `DANG_XAU_DI` khi 2 quý gần nhất đều kém
  cùng kỳ ở cả biên gộp lẫn LN.
- Thiếu quý cùng kỳ thì ghi `CHUA_DU_QUY`, không tự điền số.

### 1B. Danh sách "chu kỳ ở đáy" `chu_ky_o_day.csv`
Mã vào danh sách phải thoả tất cả các điều kiện sau:
- qua thanh khoản và qua đủ 6 cổng;
- `norm_status` ∈ {DU_LICH_SU, LICH_SU_NGAN} và LN bình quân > 0;
- LN 4 quý ÷ LN bình quân < `TROUGH_MAX_TTM_TO_NORM` (mặc định 0,8), **hoặc** có cờ `DAY_CHU_KY`;
- P/E chuẩn hoá ≤ `RANK_MAX_NORM_PE`.

Danh sách không giới hạn số mã mỗi ngành, và một mã có thể vừa ở danh sách chính vừa ở đây.
Thứ tự: mã có `QUAY_DAU` đứng trước, sau đó xếp theo `so_quy_bien_cai_thien` giảm dần, rồi theo P/E chuẩn hoá tăng dần.

### 1C. Hành vi giá (từ lịch sử giá đã tải, giá đã điều chỉnh)
- `gia_thay_doi_12t_%`, `gia_thay_doi_3t_%`.
- `vi_tri_bien_do_52t_%` = (giá − giá thấp nhất 52 tuần) ÷ (giá cao nhất 52 tuần − giá thấp nhất 52 tuần).
- `gia_tren_ma50`, `gia_tren_ma200`: đúng hoặc sai. Nếu chưa đủ số phiên để tính thì để trống và ghi lý do.
- Nhãn `GIA_NGUNG_GIAM`: giá ≥ MA50 **và** thay đổi 3 tháng ≥ `PRICE_STABLE_3M_MIN` (mặc định −5%).
- Nhãn `GIA_DA_CHAY`: thay đổi 12 tháng > `PRICE_RUN_12M` (mặc định +50%) **hoặc** vị trí trong biên độ 52 tuần > 90%.
- Nhãn `DAO_ROI`: giá < MA200 **và** thay đổi 3 tháng < `PRICE_FALLING_3M` (mặc định −15%).

### 1D. Tăng trưởng
- `ln_quy_yoy_%`: LN quý gần nhất so với cùng quý năm trước.
- `ln_ttm_yoy_%`: LN 4 quý gần nhất so với 4 quý trước đó.
- Nếu mẫu số ≤ 0 thì để trống và ghi `MAU_SO_AM`.

### 1E. Đầu ra
- `tom_tat.csv` và `suyt_lot.csv` thêm các cột: `quay_dau` (QUAY_DAU, DANG_XAU_DI hoặc trống), `so_quy_bien_cai_thien`,
  `ln_quy_yoy_%`, `gia_thay_doi_12t_%`, `vi_tri_bien_do_52t_%`, `hanh_vi_gia` (nhãn tiếng Việt).
- `chu_ky_o_day.csv` (file mới): các cột của `tom_tat.csv`, thêm `ln_4_quy_gap_binh_quan`.
- `nganh.csv` thêm `so_ma_quay_dau` và `ty_le_ma_quay_dau_%` (tính trong các mã đủ thanh khoản), để thấy ngành nào đang hồi.

## 2. Data Rules
- Giữ nguyên AGENTS.md mục 3–5 và Data Rules của V2/V3. Quý chỉ được dùng khi đã qua `available_from`.
- Giá lịch sử tính bằng nghìn đồng, nhân 1000 đúng một lần như V2. Không gọi API mới.

## 3. Required Output Schema
Như mục 1E. Cập nhật `data_contract.md`.

## 4. Required Local Checks
- `py_compile` và `pytest` xanh. Test dùng dữ liệu mẫu và ghi rõ dữ liệu đó lấy từ đâu.
- Test riêng cho: đếm quý cải thiện (cả trường hợp thiếu quý và cùng kỳ bị lỗ), từng nhãn giá, MA thiếu phiên,
  điều kiện vào `chu_ky_o_day.csv`.
- Test so sánh: bật V4 với giá trị mặc định thì danh sách chính V3 **không đổi**.
- `--replay` 29/10 vẫn ra đúng 28 mã.

## 5. Must NOT Include
- Không đổi xếp hạng chính. Không loại mã vì nhãn giá hay nhãn quay đầu, trừ khi chủ dự án chọn khác ở mục 6, câu 1.
- Không thêm thư viện, không thêm nguồn dữ liệu, không backtest, không giao dịch.

## 6. OPEN QUESTIONS cho chủ dự án
1. Tín hiệu quay đầu và hành vi giá **chỉ để thông tin** (mặc định), hay dùng để **ưu tiên** trong danh sách chính? Ví dụ:
   khi điểm rẻ ngang nhau thì mã có `QUAY_DAU` xếp trước, còn mã có `DAO_ROI` bị đẩy xuống danh sách "suýt lọt".
2. Các ngưỡng mặc định có hợp ý không?
   - quay đầu: 2 quý cải thiện liên tiếp;
   - giá ngừng giảm: giá trên MA50 và 3 tháng không giảm quá 5%;
   - giá đã chạy: tăng hơn 50% trong 12 tháng.
3. Các chỉ báo đi trước nằm ngoài BCTC:
   - chênh lệch giá bán và giá đầu vào (ống nhựa so với hạt PVC, tôn so với HRC, cước container, giá cá tra xuất khẩu, phốt pho vàng);
   - doanh thu tháng;
   - giao dịch nội bộ và giao dịch của khối ngoại.

   Mỗi loại cần một nguồn dữ liệu mới, và phải kiểm tra nguồn đó có ổn định và được phép tải tự động không.
   Bạn có muốn làm spec riêng cho phần này không, và ưu tiên ngành nào trước?
4. Kiểm chứng quá khứ: chạy lại bộ lọc vào cuối mỗi quý từ 2019, đo mức lãi 6 và 12 tháng sau đó so với VN-Index. Làm việc này
   sau V4, thành một spec riêng? ⚠️ Kết quả sẽ bị lệch, vì mã đã huỷ niêm yết biến mất khỏi dữ liệu và BCTC quá khứ là bản đã
   điều chỉnh (AGENTS.md mục 6), nên chỉ dùng để tham khảo.
