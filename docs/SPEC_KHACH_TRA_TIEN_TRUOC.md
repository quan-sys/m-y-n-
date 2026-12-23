# SPEC: Chỉ báo "khách hàng trả tiền trước"

Trạng thái: **BẢN NHÁP, CHỜ CHỦ DỰ ÁN DUYỆT.** Chưa có dòng code nào, chưa tải dữ liệu.
Ngày: 23/12/2026. Gốc: nhánh `spec/hieu-chinh-viet-nam` (PR #54).

## 0. Giải thích ngắn

**Vấn đề.** Bộ lọc chỉ nhìn lợi nhuận đã xảy ra. Ở lượt kiểm chứng sơ bộ, 44% lượt chọn của V3 rơi vào lúc lợi nhuận còn ít nhất 3 quý nữa mới
chạm đáy.

**Ý tưởng.** Khi khách đặt cọc hoặc ứng tiền, doanh nghiệp đã cầm tiền nhưng **chưa được ghi doanh thu**. Khoản này nằm ở mục "Người mua trả
tiền trước" trong bảng cân đối. Nó tăng mạnh thì doanh thu các quý sau có thể tăng, nó cạn dần thì doanh thu có thể sắp hụt.

**Cách làm.** Trả lời lần lượt hai câu hỏi. Câu 1 không đạt thì dừng, không làm câu 2.
1. Khoản này có thật sự báo trước **lợi nhuận gộp** ở Việt Nam không? (Chủ dự án góp ý 23/12: doanh thu tăng chưa chắc công ty kiếm được nhiều
   tiền hơn, nên không dùng doanh thu làm đích.)
2. Nếu có, dùng nó có giúp V3 **lãi hơn trên giá cổ phiếu** không? Chỉ câu này quyết định có đưa vào bộ lọc hay không.

## 1. Bằng chứng

| Nguồn | Kết quả | Mức đọc |
|---|---|---|
| Cui, Qu & Gao 2024, Trung Quốc, 2004–2019 | Báo trước doanh thu 1–4 quý tới, kể cả khi đã tính tăng trưởng hiện tại. Mua nhóm tăng nhiều, bán nhóm giảm nhiều lãi vượt trội 0,5–1%/tháng | Đọc bảng kết quả |
| Zhong, Wang & Zhou 2017, Trung Quốc | Báo trước tăng trưởng doanh thu và biên lợi nhuận hai năm tới | Tóm tắt |
| Wasan và cộng sự 2022, Ấn Độ, S&P BSE 500 | Doanh thu chưa thực hiện tăng thì lợi nhuận cổ phiếu sau đó cao hơn | Tóm tắt |
| Việt Nam | **Chưa tìm thấy bài nào kiểm định.** Báo chí hay gọi khoản này là "của để dành" của doanh nghiệp bất động sản | Đã tìm, không có |

⚠️ Khác với spec trước, lần này không có bằng chứng Việt Nam. Vì vậy phải làm câu 1 trước.

**Dữ liệu của mình** (128 mã có BCTC đã lưu ở lần chạy 29/10/2026):
- 127/128 mã có số khác 0 ở mục này, nhưng thường rất nhỏ: trung vị 0,8% tổng tài sản.
- Trong 112 mã ghép được với vốn hóa ngày 30/6/2025, 63 mã có khoản này trên 1% vốn hóa và 32 mã trên 5%.
- Lớn nhất ở dịch vụ dầu khí, xây dựng và vật liệu, du lịch, bất động sản.
- Vậy chỉ báo này **chỉ nói được về khoảng một nửa số mã**. Với phần còn lại, bộ lọc phải giữ nguyên.

## 2. Data Rules

- Nguồn: BCTC quý của Vietcap, cùng nguồn bộ lọc đang dùng. Cần bảng cân đối và kết quả kinh doanh, khoảng 486 lượt tải cho 243 mã.
  Lịch sử đang lưu trong repo chưa có mục này, dữ liệu thô chỉ có 4 quý gần nhất.
- Mục dùng: `advances_from_customers` + `long_term_advances_from_customers`, và `gross_profit` theo quý.
- **Không** cộng doanh thu chưa thực hiện. Ở khu công nghiệp, khoản đó thường là tiền thuê đất trả một lần rồi chia ra nhiều năm, không báo trước
  doanh thu quý tới.
- Quý chỉ được dùng khi đã công bố: `available_from` = cuối quý + 30 ngày. Thiếu số thì ghi `MISSING_DATA`, không thay bằng 0.
- Kiểm chéo: lợi nhuận quý và tiền mặt vừa tải phải khớp bản đã lưu. Lệch hơn 1% ở trên 5% số ô thì dừng và báo.

## 3. Scope

### 3A. Công thức, một phương án duy nhất
- `thay_doi_tra_truoc` = (khoản trả trước quý mới nhất đã công bố − cùng quý năm trước) ÷ vốn hóa ngày chọn. So cùng quý năm trước để bỏ mùa vụ, theo
  cách của Cui và cộng sự.
- **Mã áp dụng được:** khoản trả trước từ 1% vốn hóa trở lên ở quý này hoặc cùng quý năm trước ⚠️.

### 3B. Câu 1: có báo trước lợi nhuận gộp không?
- Mỗi quý, trong các mã áp dụng được, đo tương quan thứ hạng giữa `thay_doi_tra_truoc` và mức thay đổi lợi nhuận gộp 4 quý **sau** so với 4 quý trước đó (chia
  vốn hóa), sau khi trừ phần đã giải thích được bằng mức thay đổi lợi nhuận gộp hiện tại.
- **Đạt:** trung bình dương ở cả trước 2024 và từ 2024, và dương ở ít nhất 60% số quý. Quý dưới 20 mã thì bỏ qua.

### 3C. Câu 2: có giúp V3 không?
- **L1:** trong các mã áp dụng được, loại một phần ba có `thay_doi_tra_truoc` thấp nhất. Mã không áp dụng được thì không bị đụng tới.
- Chấm đúng như `docs/SPEC_HIEU_CHINH_VIET_NAM.md` mục 2C: tốt hơn V3 gốc ở cả bốn ô và ở ít nhất 60% số lần chọn.
- Thêm một điều kiện: tỷ trọng lượt chọn còn từ 3 quý nữa mới tới đáy lợi nhuận phải **giảm** so với V3 gốc.
- Đạt thì kiểm tiếp trên khoảng 400 mã chưa xem. Không đạt thì ghi lại và dừng, không sửa công thức rồi thử lại.

## 4. Rủi ro
- ⚠️ **Vẫn là số trong BCTC.** Nó đi trước doanh thu và lợi nhuận, nhưng chỉ biết sau khi công ty nộp báo cáo, và giá có thể đã phản ánh trước đó.
- ⚠️ **Dấu có thể ngược.** Khoản trả trước giảm vì vừa bàn giao nhà thì doanh thu quý đó tăng vọt. Đây có thể là đỉnh lợi nhuận, cũng có thể là
  chuyện bình thường giữa hai dự án.
- ⚠️ **Dự án treo.** Tiền cọc tăng nhưng dự án kẹt pháp lý thì doanh thu không về.
- ⚠️ **Dùng lại cùng 243 mã.** Đây là thay đổi thứ năm thử trên cùng dữ liệu, nên càng dễ có cái đạt do may. Vì vậy vòng 400 mã là bắt buộc.
- ⚠️ BCTC là bản đã điều chỉnh, mẫu chỉ gồm mã còn sống, và từ 2024 chỉ có khoảng 2 giai đoạn 12 tháng độc lập.

## 5. Required Output Schema
- `data/fundamentals/advances/<ngày tải>/`: ticker, quarter, period_end, available_from, item_id, value, `source`, `as_of`, `data_status`.
- `kiem_chung/<ngày chạy>/tra_truoc_cau_1.csv`, `tra_truoc_cau_2.csv`, kể cả khi không đạt.
- `docs/BAO_CAO_KHACH_TRA_TIEN_TRUOC.md`, có mục thiên lệch.

## 6. Required Local Checks
- `py_compile`, `pytest` xanh. Test chống nhìn trước, test mã không áp dụng được không bị loại, test tắt L1 thì ra đúng V3 gốc.
- Code và điều kiện đạt được commit trước khi xem kết quả.

## 7. Must NOT Include
- Không sửa `config/`, công thức hay thứ hạng V2/V3. Không thêm thư viện. Không thêm chỉ báo khác vào cùng lượt chạy.

## 8. OPEN QUESTIONS cho chủ dự án
1. Duyệt chạy câu 1, và chạy tiếp câu 2 nếu câu 1 đạt?
2. Khi chạy, cho phép môi trường này truy cập `iq.vietcap.com.vn` để tải dữ liệu?

## 9. Nguồn
- Cui, Qu & Gao (2024), *China Journal of Accounting Studies* 12(2): https://www.pbcsf.tsinghua.edu.cn/__local/8/CE/4A/64A4734AC31F3A754D8A1D57639_9A3BE487_15DE5F.pdf
- Zhong, Wang & Zhou (2017), *Asian Review of Accounting* 25(4): https://ideas.repec.Org/a/eme/arapps/ara-11-2015-0118.html
- Wasan, Mulchandani & Mulchandani (2022), *Journal of International Accounting, Auditing and Taxation* 46: https://ideas.repec.org/a/eee/jiaata/v46y2022ics1061951821000665.html
