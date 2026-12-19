# SPEC: Kiểm chứng quá khứ — bộ lọc có lợi thế không, và "tới muộn" đến mức nào

Trạng thái: **ĐÃ DUYỆT 19/12/2026** (chủ dự án chọn "Duyệt, kiểm cả V2 và V3"). Đang ở bước 1 (thăm dò dữ liệu).
Ngày: 19/12/2026. Gốc: nhánh `spec/screener-v3-chu-ky` (bộ lọc V3, PR #52). Spec V4 (`SPEC_SCREENER_V4_QUAY_DAU.md`) tạm gác đến khi có kết quả kiểm chứng.

## 0. Giải thích ngắn bằng tiếng Việt đời thường

**Câu hỏi của chủ dự án.** "Bộ lọc có thiếu chỉ báo sớm (leading) không, thiếu ở mức nào?" Chủ dự án không tự kiểm được các chỉ báo do AI đề xuất,
nên cần **bằng chứng bằng số**, không phải lời giải thích.

**Cách làm.** Quay ngược thời gian. Cuối mỗi quý trong quá khứ, chạy lại bộ lọc **chỉ với dữ liệu đã công bố tại thời điểm đó**, ghi lại danh sách mã,
rồi xem điều gì xảy ra sau đó với giá và với lợi nhuận của các mã ấy.

**Ba câu hỏi, ba bảng kết quả.**
1. **Bộ lọc có lợi thế không?** Danh sách lãi hay lỗ bao nhiêu sau 3, 6 và 12 tháng so với VN-Index, và bao nhiêu phần trăm số lần thắng chỉ số.
2. **Có bị "tới muộn" không?** Với mỗi mã được chọn, lợi nhuận các quý sau đó còn giảm tiếp hay đã chạm đáy? Giá đáy nằm trước hay sau ngày chọn?
   Nếu phần lớn mã thua lỗ là mã mà lợi nhuận còn giảm tiếp sau khi chọn, thì bộ lọc thiếu tín hiệu sớm, và bảng này cho biết thiếu bao nhiêu
   (ví dụ: "mua sớm trước đáy lợi nhuận trung bình 2 quý, nhóm này kém VN-Index 12%").
3. **Thêm tín hiệu có tốt hơn thật không?** Thử một vài tín hiệu đơn giản ("quay đầu", "giá đã ngừng giảm"). Chỉ dùng giai đoạn đầu để chọn ngưỡng,
   rồi kiểm trên giai đoạn sau, là giai đoạn không được dùng để thiết kế. Tín hiệu chỉ được coi là có ích nếu nó tốt hơn ở **giai đoạn kiểm**.

**Kết quả cho chủ dự án.** Một báo cáo tiếng Việt với vài bảng ngắn, kèm file chi tiết từng lần chọn, từng mã. Không cần đọc code để đánh giá.

**Không làm.** Không đổi bộ lọc V3, không thêm tín hiệu vào bộ lọc thật (việc đó để spec sau, nếu số liệu ủng hộ), không giao dịch.

**Rủi ro và giới hạn (quan trọng).**
- ⚠️ Mã đã huỷ niêm yết không còn trong nguồn dữ liệu, nên kết quả sẽ **đẹp hơn thực tế** (thiên lệch sống sót).
- ⚠️ BCTC quá khứ là bản **đã điều chỉnh lại**, không phải bản thị trường thấy lúc đó.
- ⚠️ VN-Index là chỉ số giá, không tính cổ tức, nên so sánh thiên vị cho bộ lọc khoảng bằng tỷ suất cổ tức thị trường mỗi năm.
- ⚠️ Mẫu nhỏ: khoảng 20–30 lần chọn. Đủ để thấy xu hướng, **không đủ** để chắc chắn.
- ❌ Không kiểm được tài liệu đại hội cổ đông, báo cáo thường niên, kế hoạch kinh doanh hay tin nội bộ. Phần đó vẫn do chủ dự án tự đánh giá.

## 1. Scope

### 1A. Mốc thời gian
- Ngày đánh giá: cuối mỗi quý (31/3, 30/6, 30/9, 31/12). Ngày "mua" giả định là phiên giao dịch đầu tiên **sau** ngày đánh giá.
- Dữ liệu năm Vietcap bắt đầu từ 2018. Lợi nhuận bình quân cần ít nhất 3 năm (V3: `NORM_MIN_YEARS`), nên bộ lọc V3 chỉ kiểm được từ khoảng **Q2/2021**.
  Bình quân đủ 5 năm chỉ có từ khoảng Q2/2023 ⚠️.
- Để có mẫu dài hơn, chạy thêm **bộ lọc V2** (chỉ dùng lợi nhuận 4 quý) từ khoảng Q1/2019. So sánh V2 với V3 trên cùng giai đoạn cũng cho thấy việc dùng lợi nhuận bình quân có giúp được gì không.
- Giai đoạn thiết kế: các lần chọn trước 1/1/2024. Giai đoạn kiểm: từ 1/1/2024. Ngưỡng của các tín hiệu thử chỉ được chọn trên giai đoạn thiết kế.

### 1B. Tái tạo bộ lọc tại từng ngày (point-in-time)
- BCTC: chỉ dùng kỳ đã qua `available_from` (LAG_QUARTER=30, LAG_ANNUAL=90, theo AGENTS.md mục 4).
- Thanh khoản: trung vị giá trị giao dịch 20 phiên trước ngày đánh giá, cùng ngưỡng như V2/V3.
- 6 cổng chất lượng: tính bằng đúng hàm hiện có, trên dữ liệu năm đã công bố tại ngày đó.
- Ngành ICB: dùng phân ngành hiện tại ⚠️ (nguồn không có phân ngành theo thời gian).
- Số cổ phiếu tại từng ngày: ước bằng **vốn góp trên CĐKT quý gần nhất đã công bố ÷ 10.000 đ** ⚠️. Lý do: nguồn KBS chỉ có số cổ phiếu hiện tại.
  Sai số do cổ phiếu quỹ được ghi nhận, không sửa.
- Giá dùng tính vốn hoá phải là giá **chưa điều chỉnh** tại ngày đó; giá dùng đo lợi nhuận đầu tư phải là giá **đã điều chỉnh** cổ tức và chia tách.
  ❓ Cần kiểm tra giá KBS đang trả là loại nào trước khi code (mục 1E, bước 1).

### 1C. Đo kết quả
Với mỗi lần chọn (mỗi ngày đánh giá) và từng mã trong danh sách:
- Lợi nhuận 3, 6 và 12 tháng tính bằng giá đã điều chỉnh, so với VN-Index cùng khoảng thời gian. Danh sách được tính như **chia đều tiền cho mỗi mã**.
  Mã bị huỷ niêm yết hoặc mất giá giữa chừng thì ghi `MISSING_DATA`, không bỏ im lặng.
- Bảng 1: trung vị và trung bình lợi nhuận vượt chỉ số, tỷ lệ số lần danh sách thắng VN-Index, lần tệ nhất, tách theo giai đoạn thiết kế và giai đoạn kiểm.

### 1D. Đo "tới muộn"
Với mỗi mã được chọn:
- `quy_den_day_ln`: số quý từ ngày chọn đến khi LN 4 quý chạm đáy. Bằng 0 nếu đáy đã qua trước ngày chọn; dương nếu lợi nhuận còn giảm tiếp sau khi chọn.
  Chỉ dùng BCTC công bố sau ngày chọn **để đo kết quả**, không bao giờ để chọn mã.
- `thang_tu_day_gia`: số tháng từ giá thấp nhất 12 tháng trước ngày chọn đến ngày chọn. Ngoài ra ghi giá còn giảm thêm bao nhiêu sau ngày chọn.
- Bảng 2 chia mã thành 3 nhóm: "chọn sau đáy lợi nhuận", "chọn trước đáy 1–2 quý", "chọn trước đáy ≥ 3 quý", kèm lợi nhuận 6 và 12 tháng của từng nhóm.
  Đây là câu trả lời bằng số cho câu hỏi "thiếu leading ở mức nào".

### 1E. Thử tín hiệu (chỉ để đo, không đưa vào bộ lọc thật)
- A: **quay đầu**: biên gộp và LN quý cải thiện so với cùng kỳ ≥ 2 quý liên tiếp (định nghĩa như V4 mục 1A).
- B: **giá đã ngừng giảm**: giá ≥ MA50 và 3 tháng không giảm quá 5% (như V4 mục 1C).
- C: A và B cùng lúc.
- Với mỗi tín hiệu, so danh sách gốc với danh sách đã lọc thêm tín hiệu, trên **giai đoạn kiểm**.
- Bảng 3 ghi lợi nhuận vượt chỉ số, tỷ lệ thắng và số mã còn lại.

### 1F. Các bước
1. **Thăm dò dữ liệu (chạy trên máy chủ dự án, không sửa code bộ lọc):**
   - giá KBS là loại đã điều chỉnh hay chưa;
   - lấy được giá về tận 2018 bằng một lần gọi hay phải chia nhỏ;
   - nguồn lịch sử VN-Index;
   - BCTC quý có đủ từ 2018 cho các mã đang niêm yết.

   Báo cáo kết quả thăm dò cho chủ dự án trước khi code tiếp.
2. Code phần tái tạo và đo (`scripts/kiem_chung.py`, `src/kiem_chung/`), dùng lại hàm của V3, kèm test bằng dữ liệu mẫu.
3. Chạy trên máy chủ dự án. Lần đầu phải tải lịch sử giá khoảng 8 năm cho khoảng 640 mã, mất thêm khoảng 1–2 giờ ⚠️.
4. Viết báo cáo tiếng Việt `docs/BAO_CAO_KIEM_CHUNG.md` với 3 bảng và mục "Các thiên lệch đã biết" (bắt buộc theo AGENTS.md mục 6).

## 2. Data Rules
- AGENTS.md mục 3–6: không bịa số; thiếu thì ghi `MISSING_DATA`; tôn trọng `available_from`; báo cáo phải có mục thiên lệch.
- Dữ liệu sau ngày chọn chỉ dùng để **đo kết quả**, không bao giờ dùng để chọn mã. Có test riêng cho điều này.
- Không dùng phân ngành, số cổ phiếu hay giá chưa có tại ngày đánh giá, trừ các xấp xỉ ⚠️ đã ghi ở mục 1B.

## 3. Required Output Schema
- `kiem_chung/<ngày chạy>/lan_chon.csv`: mỗi lần chọn một dòng (ngày, phiên bản bộ lọc, số mã, lợi nhuận 3/6/12 tháng, VN-Index, chênh lệch).
- `kiem_chung/<ngày chạy>/tung_ma.csv`: mỗi mã trong mỗi lần chọn một dòng (chỉ số lúc chọn, lợi nhuận sau đó, `quy_den_day_ln`, `thang_tu_day_gia`, các tín hiệu A/B/C).
- `docs/BAO_CAO_KIEM_CHUNG.md`. Cập nhật `data_contract.md`.

## 4. Required Local Checks
- `py_compile`, `pytest` xanh. Test bằng dữ liệu mẫu ghi rõ nguồn gốc.
- Test chống nhìn trước tương lai: với một mã mẫu, đổi số liệu **sau** ngày chọn thì danh sách tại ngày chọn không được đổi.
- Test đối chiếu: tái tạo tại ngày 29/10/2026 với quy tắc của lần chạy 29/10 phải ra gần đúng 28 mã. Sai khác nào cũng phải giải thích được (số cổ phiếu ước bằng vốn góp, giá…).

## 5. Must NOT Include
- Không đổi bộ lọc V3, không thêm tín hiệu vào bộ lọc thật. Không tối ưu ngưỡng trên giai đoạn kiểm.
- Không tính Sharpe, alpha hay chỉ số rủi ro phức tạp. Chỉ dùng các số mà người không chuyên đọc được.
- Không thêm thư viện, không giao dịch, không khuyến nghị mua bán.

## 6. OPEN QUESTIONS cho chủ dự án
1. Duyệt kế hoạch này, kể cả việc tải lịch sử giá khoảng 8 năm (lần đầu mất thêm khoảng 1–2 giờ trên máy bạn)?
2. Kiểm cả V2 (từ 2019) lẫn V3 (từ 2021), hay chỉ V3?
3. Ranh giới giai đoạn thiết kế và giai đoạn kiểm là 1/1/2024. Có hợp ý không?
