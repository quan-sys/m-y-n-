# SPEC: Hiệu chỉnh bộ lọc theo bằng chứng ở Việt Nam

Trạng thái: **ĐÃ DUYỆT 23/12/2026** (chủ dự án nhắn "ok chạy đi bro"). Vòng 1 chạy lần đầu trên giá gốc bị sai
(mục 2E); chạy lại với giá đúng thì H1 đạt và đi tiếp vòng 2. Kết quả: `docs/BAO_CAO_HIEU_CHINH.md`.
Ngày: 23/12/2026. Gốc: nhánh `feat/kiem-chung-qua-khu` (PR #53). Hướng do chủ dự án chọn 23/12: đọc nghiên cứu Việt Nam, chạy lại
định lượng, kết hợp với thông số của sách *Quantitative Value*.

## 0. Giải thích ngắn

**Vấn đề.** Vài ngưỡng của bộ lọc lấy từ thị trường Mỹ. Nếu tự dò ngưỡng cho quá khứ đẹp thì dễ overfitting. Nếu chờ danh sách mới
chạy thêm vài năm thì quá chậm.

**Cách làm.** Bài nghiên cứu Việt Nam quyết định **thử cái gì**. Dữ liệu của mình chỉ trả lời **đạt hay không đạt**. Các bài này phần lớn dùng dữ liệu
2007–2022, còn kiểm chứng của mình là 2020–2026, nên chúng là bằng chứng gần như độc lập, không phải chờ thêm.

**Bài kiểm kín.** Lượt sơ bộ chỉ dùng 243 mã. Còn khoảng 400 mã HOSE/HNX phi tài chính chưa ai xem kết quả. Thay đổi nào đạt trên 243 mã
phải đạt tiếp trên nhóm này mới được đưa vào bộ lọc.

**Không làm.** Không dò lưới ngưỡng, không đổi V2/V3 trong spec này.

## 1. Bằng chứng

Mức đọc: **T** = đọc toàn văn hoặc bảng kết quả, **A** = chỉ đọc tóm tắt hay trang giới thiệu.

| Thông số đang dùng | Bằng chứng ở Việt Nam | Dữ liệu của mình (243 mã, giữ 12 tháng) | Quyết định |
|---|---|---|---|
| Loại 10% mã có accruals cao nhất | Đặng & Trần 2019 (T): nhóm accruals thấp nhất lãi hơn nhóm cao nhất 7,6 điểm %/năm, t = 2,25; 579 mã, 2008–2018 | Mã bị loại kém hơn ở 14/16 lần trước 2024, 5/6 lần từ 2024 | **Giữ nguyên** |
| M-Score, ngưỡng −1,78 | Độ chính xác thấp: 44,7% và 48,4% theo bài tổng quan của Tiêu & Hoàng 2025 (T). Bùi và cộng sự 2021 (T): ngưỡng −1,84 nhưng mô hình giải thích rất ít (pseudo R² 0,02–0,07) | Có ích trước 2024 (15/16 lần), không có ích từ 2024 (1/6 lần) | **Thử H1** |
| Rẻ = trung bình thứ hạng E/P và EBIT/TEV | Huang, Liu & Shu 2023 (T): E/P là thước đo giá trị tốt nhất (t = 2,08), B/M và CP không có ý nghĩa. EBIT/TEV chưa được thử | Hai thước đo gần giống nhau | **Thử H2** |
| Không dùng giá để lọc | Cùng bài: mã gần đỉnh 52 tuần lãi hơn, 0,33%/tuần, t = 2,49; dữ liệu tháng t = 2,39. Yếu đi khi thêm yếu tố khác (t = 1,39). Momentum: Huang không thấy, Võ & Trương 2018 (A) thấy | Chưa xem | **Thử H3** |
| F-Score chỉ kiểm đủ dữ liệu, không xét điểm | Hồ và cộng sự 2022 (A): mua điểm cao, bán điểm thấp lãi hơn 30%/năm. Phạm và cộng sự 2024 (A): điểm cao thì lãi hơn, HOSE 2008–2022 | Điểm cao **không** hơn điểm thấp | **Thử H4**, dự đoán không đạt |
| Khối ngoại mua ròng: không dùng (chủ dự án hỏi 23/12) | Võ 2017 (A): khối ngoại mua sau khi giá tăng. Nghiên cứu 27 ngân hàng 2006–2023 (T): giá tăng thêm 1,08% trong ngày, 0,17% hôm sau | Toàn sàn HOSE 2012–7/2026: cùng ngày thì khớp, 250 phiên sau hơn 3,1 điểm % ở 2012–2019 nhưng kém 9,8 điểm % từ 2020. Mẫu 40 mã từ 2020: không báo trước | Không thêm |
| Tốc độ tăng tài sản: không dùng | Võ & Bùi 2016 (A) và Huang 2023 (T): không có tác dụng | Chưa xem | Không thêm |
| Cổng kiệt quệ tài chính | Bài PLOS ONE 2023 (T): EBIT ÷ lãi vay dưới 1 là dấu hiệu tốt, 500 mã, 2012–2021. Bài đo kiệt quệ, không đo lợi nhuận cổ phiếu | Quá ít mã bị cổng này loại (107 lượt) | Giữ nguyên |
| Thanh khoản ≥ 3 tỷ đồng/ngày | Trái chiều: Huang 2023 (T) thấy mã kém thanh khoản lãi hơn; Võ & Bùi 2016 (A) thấy ngược lại | Không đo | Đặt theo **số vốn**, không theo lợi nhuận (mục 2B) |
| Lợi nhuận bình quân 5 năm | Không tìm thấy bài Việt Nam nào so 3 năm với 5 năm | Không đo | Giữ nguyên, vì không có lý do để đổi |

**Chuyện ngành ít mã.** Quý 1/2026, trong 148 mã đủ thanh khoản có 10/25 ngành chỉ 1–2 mã. V3 xếp hạng trên toàn thị trường nên không bị
ảnh hưởng. Không thêm bất kỳ quy tắc nào so sánh trong ngành.

## 2. Scope

### 2A. Bốn thay đổi được thử, cố định trước khi chạy
Mỗi thay đổi có **đúng một** phương án, thử riêng từng cái trên V3 bản 4 cổng.
- **H1:** thay ngưỡng M-Score −1,78 bằng "loại 10% mã có M-Score cao nhất tại ngày đó", cùng kiểu với cổng accruals.
- **H2:** xếp hạng chỉ bằng E/P bình quân, bỏ EBIT/TEV.
- **H3:** loại một phần ba số mã xa đỉnh 52 tuần nhất (giá điều chỉnh ÷ giá cao nhất 250 phiên).
- **H4:** loại mã có F-Score từ 4 trở xuống.
- Cuối cùng gộp các thay đổi đã đạt và chạy **một lần**.

### 2B. Thanh khoản theo số vốn
Quy tắc: tiền mua mỗi mã không quá 10% giá trị giao dịch trung vị một ngày ⚠️. Mức 3 tỷ hiện tại ứng với tối đa 300 triệu đồng mỗi mã.

### 2C. Thước đo và điều kiện đạt
- Thước đo chính: lợi nhuận 12 tháng của danh sách trừ rổ thanh khoản cùng ngày, **sau khi bỏ mã tăng mạnh nhất** trong mỗi danh sách.
- Vòng 1, trên 243 mã: tốt hơn V3 gốc ở **cả bốn ô** (trước và từ 2024 × hai nửa số mã, chia theo thứ tự chữ cái chẵn/lẻ) và ở ít nhất
  60% số lần chọn.
- Vòng 2, trên khoảng 400 mã chưa xem: tốt hơn V3 gốc ở cả hai giai đoạn. Chỉ chạy một lần.
- Riêng H3: kiểm thêm trên giá 2010–2019 đã lưu, giai đoạn chưa xem. Chỉ cần giá nên không vướng BCTC.
- Cách đọc điều kiện, chốt trước khi chạy: so từng ngày chọn với V3 gốc cùng ngày (rổ thanh khoản tự triệt tiêu trong phép trừ). Danh sách
  hoặc nửa danh sách dưới 3 mã thì bỏ qua ngày đó. Tỷ lệ 60% chỉ tính trên các ngày hai danh sách khác nhau. Mã thiếu F-Score hoặc
  thiếu 200 phiên giá thì không bị H4, H3 loại. Phần giá 2010–2019 của H3 so rổ sau khi loại với cả rổ, cần dương ở cả 2010–2014 và
  2015–2018 và thắng ít nhất 60% số lần.
- Không đạt thì giữ thông số cũ. Không sửa phương án rồi thử lại.

### 2D. Các bước
1. Code vòng 1 (dùng lại `scripts/kiem_chung.py`), chạy trên dữ liệu đã lưu, không cần máy chủ dự án.
2. Đo sai số giá KBS trên máy DESKTOP-6JLB9EI, rồi tải dữ liệu nhóm khoảng 400 mã.
3. Chạy vòng 2, viết báo cáo. Thay đổi nào đạt thì mới viết spec sửa bộ lọc.

### 2E. Sửa giá gốc và cách chấm vòng 2, chốt 23/12 trước khi xem kết quả vòng 2
- **Lỗi dữ liệu.** Giá chưa điều chỉnh dựng lại trong `data/price_history/2026-07-24` lệch trên 20% so với giá đóng cửa thật ở khoảng 15% số điểm
  (ví dụ PHR ngày 29/9/2023: 82,6 so với giá thật 47,4). Vốn hóa sai làm mã trông đắt hoặc rẻ sai. Từ đây dùng giá đóng cửa của CafeF.
- **Vòng 1 chạy lại** với đúng bốn thay đổi và điều kiện cũ, chỉ thay giá đầu vào.
- **Vòng 2** chỉ cho H1, chạy một lần, bộ lọc chỉ được chọn trong nhóm mã tải thêm (`--nhom MOI`). Đạt khi chênh lệch trung bình dương ở cả trước
  2024 và từ 2024. Nếu giai đoạn nào trung bình dưới 10 mã mỗi lần chọn thì giai đoạn đó ghi "không đủ mẫu".
- Kết quả trên toàn bộ mã (`TAT_CA`) chỉ để tham khảo, vì phần lớn là 243 mã đã xem.

## 3. Rủi ro
- ⚠️ **Vẫn có thể trúng do may.** Nếu cả bốn thay đổi đều vô dụng, khả năng ít nhất một cái qua vòng 1 là khoảng 23%, tính thô với giả định bốn
  ô độc lập. Vòng 2 có để giảm con số này.
- ⚠️ **Đã xem trước một phần.** Kết quả của M-Score, accruals, E/P và F-Score trên 243 mã đã được xem ngày 23/12, trước khi viết spec. H3 chưa xem,
  nhưng tín hiệu gần giống (giá trên trung bình 50 phiên) đã xem và không có tác dụng rõ.
- ⚠️ Nhóm 400 mã phần lớn kém thanh khoản, số mã đủ điều kiện mỗi quý có thể ít. Nếu trung bình dưới 10 mã mỗi lần chọn thì vòng 2 ghi
  "không đủ mẫu", không ghi "đạt".
- ⚠️ Các thiên lệch trong `docs/BAO_CAO_KIEM_CHUNG.md` vẫn còn nguyên. Các bài báo cũng có thể chỉ đăng kết quả đẹp.
- ⚠️ Hai bài về F-Score và vài bài khác mới đọc tóm tắt.

## 4. Required Output Schema
- `kiem_chung/<ngày chạy>/hieu_chinh.csv`: mỗi thay đổi, mỗi ô, mỗi vòng một dòng, **kể cả thay đổi không đạt**, kèm `source`, `as_of`, `data_status`.
- `docs/BAO_CAO_HIEU_CHINH.md`, có mục thiên lệch.

## 5. Required Local Checks
- `py_compile`, `pytest` xanh. Test chống nhìn trước cho H1–H4. Test H1–H4 tắt thì ra đúng danh sách V3 gốc.

## 6. Must NOT Include
- Không đổi `config/screen.yaml`, `config/screener.yaml` hay thứ hạng V2/V3. Không thêm thay đổi thứ năm. Không thêm thư viện.

## 7. OPEN QUESTIONS cho chủ dự án
1. Duyệt bốn thay đổi H1–H4 và điều kiện đạt ở mục 2C?
2. Mỗi mã dự định mua tối đa bao nhiêu tiền? (để đặt mức thanh khoản ở mục 2B)

## 8. Nguồn
- Huang, Liu & Shu (2023), *Pacific-Basin Finance Journal* 82, 102176: https://www.pbcsf.tsinghua.edu.cn/__local/7/F5/A9/E0366D36DF73499C8CBFB66C505_4D50779F_1C1EEF.pdf
- Đặng & Trần (2019), *JAFEB* 6(4): https://www.koreascience.or.kr/article/JAKO201915658234145.pdf
- Bùi và cộng sự (2021), *VNU Journal of Science* 37(1): https://js.vnu.edu.vn/EAB/article/view/4494/3997
- Tiêu & Hoàng (2025), *Tạp chí Khoa học Kinh tế* 12(05): https://vjol.info.vn/index.php/due/article/download/125166/102817
- Hồ và cộng sự (2022), *IJOEM* 18(10): https://ideas.repec.org/a/eme/ijoemp/ijoem-03-2020-0279.html
- Phạm, Hoàng & Lê (2024), *Tạp chí Khoa học ĐH Mở TP.HCM* 19(5): https://ideas.repec.org/a/bjw/econvi/v19y2024i5p46-58.html
- Võ & Trương (2018), momentum: https://ideas.repec.org/a/eee/beexfi/v17y2018icp10-15.html
- Võ & Bùi (2016), thanh khoản: https://ideas.repec.org/a/ids/ijmefi/v9y2016i1p67-89.html ; tăng tài sản: https://ideas.repec.org/a/ids/afasfa/v6y2016i4p289-304.html
- Kiệt quệ tài chính, 500 mã, 2012–2021: https://pmc.ncbi.nlm.nih.gov/articles/PMC10204956/
- Võ (2017), khối ngoại: https://econpapers.repec.org/RePEc:eee:finana:v:52:y:2017:i:c:p:88-93 ; 27 ngân hàng: https://publisher.unimas.my/ojs/index.php/IJBS/article/download/9543/2392
