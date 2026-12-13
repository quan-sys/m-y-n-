# SPEC SCREENER V3: Tránh bẫy chu kỳ và so sánh ngành

Trạng thái: **ĐÃ DUYỆT 13/12/2026** (chủ dự án duyệt với giá trị mặc định, kèm yêu cầu: không loại và không trừ điểm mã nào chỉ vì nó là mã chu kỳ). Ghi chú triển khai ở mục 7.
Ngày: 13/12/2026. Gốc: `main` @ `ead2591` (bộ lọc V2, `docs/SPEC_SCREENER_V2_LEAN.md`).

## 0. Giải thích ngắn bằng tiếng Việt đời thường

**Vấn đề.** Lần chạy thật 13/12/2026 ra 26 mã. Phần lớn là mã chu kỳ: dầu khí, vận tải biển, thép, cao su, hoá chất.
Lý do: bộ lọc chấm "rẻ" bằng lợi nhuận **4 quý gần nhất**. Mã đang ở đỉnh chu kỳ có lợi nhuận phình to nên P/E trông rất thấp,
trong khi thị trường đã biết lợi nhuận đó khó giữ. Phương pháp gốc (sách *Quantitative Value*) dùng lợi nhuận **bình quân nhiều năm**
chính để tránh bẫy này. Bản cũ chưa làm được vì vnstock miễn phí chỉ trả 4 kỳ. Nguồn Vietcap hiện có BCTC năm 2018–2025.

**Ví dụ ✅ (tính từ `archive/runs/2026-10-29/current_valuations.csv` và BCTC năm đã lưu `data/fundamentals/annual_pit/`, LN công ty mẹ, chưa bỏ lợi nhuận khác).** POW: P/E theo 4 quý là 6,4, nhưng theo LN bình quân 2021–2025 là 22,5,
vì LN 4 quý gần nhất gấp 3,5 lần mức bình quân. NVL: 5,9 so với 97. Ngược lại, DGC theo LN bình quân còn rẻ hơn (5,9 → 3,7),
vì lợi nhuận hiện tại đang thấp hơn mức thường ngày. Bộ lọc mới sẽ đẩy POW và NVL xuống, và giữ những mã như DGC, TCM, HDG.

**Thay đổi chính (5 phần).**
1. **Định giá theo lợi nhuận bình quân 5 năm**, đã bỏ phần "lợi nhuận khác" (thường là khoản một lần: thanh lý, bồi thường đất…). Xếp hạng theo con số này.
2. **Cờ "có thể đang ở đỉnh chu kỳ"**: bật khi biên lợi nhuận gộp hiện tại cao hơn nhiều so với bình quân 5 năm của chính mã đó.
3. **Nhãn ngành chu kỳ** (dầu khí, kim loại, hoá chất, vận tải thuỷ, cao su, giấy, bất động sản, vật liệu xây dựng, thuỷ sản). Chỉ là nhãn, không loại mã.
4. **Tối đa 3 mã mỗi ngành** trong danh sách chính, kèm cột "rẻ hơn trung vị ngành bao nhiêu %". Thêm danh sách **"suýt lọt"** (15 mã kế tiếp).
5. **Bảng tổng quan ngành** (`nganh.csv`): mỗi ngành một dòng, so P/E và biên lợi nhuận hiện tại với bình quân 5 năm, để thấy ngành nào đang "nóng" và ngành nào bị bỏ quên.

**Mã có ít năm dữ liệu.** Kiểm tra 13/12: trong 116 mã đủ thanh khoản, 106 mã có đủ 8 năm, 5 mã có 5–7 năm, 5 mã có dưới 5 năm (DMX, GEL, MZG, TAL, VVS).
Từ 5 năm trở lên thì tính bình thường. Có 3–4 năm thì tính trên số năm đang có và gắn nhãn `LICH_SU_NGAN`. Dưới 3 năm thì không xếp hạng được.
Những mã này được đưa vào danh sách riêng, kèm một con số **ước theo biên lợi nhuận bình quân ngành** để tham khảo. Con số ước này không dùng để xếp hạng (xem mục 6, câu 2).

**Không làm.** Không đổi 6 cổng chất lượng, không đổi công thức E/P và EBIT/TEV 4 quý (vẫn hiện trong file để so), không thêm thư viện, không backtest.

**Rủi ro.** ⚠️ 8 năm dữ liệu (2018–2025) chỉ chứa 1–2 chu kỳ ngành. Với ngành chu kỳ dài như thép hay dầu khí, bình quân 5 năm vẫn có thể lệch.
⚠️ Bình quân 5 năm hơi bất lợi cho công ty đang tăng trưởng thật (lợi nhuận quá khứ nhỏ hơn hiện tại). Danh sách vẫn chỉ là điểm bắt đầu nghiên cứu, không phải khuyến nghị mua.

## 1. Scope

### 1A. Lợi nhuận bình thường hoá (theo năm tài chính, đã qua `available_from`)
⚠️ Đây là công thức **mới**, chưa có trong THE PLAN (AGENTS.md mục 5). Duyệt spec này nghĩa là duyệt đúng công thức dưới đây; code phải làm y như vậy.
Dùng các năm tài chính đã công bố tính đến ngày chạy, tối đa `NORM_YEARS` năm gần nhất (mặc định 5).
- `ln_cot_loi_me_y` = LN công ty mẹ năm y − `net_other_income_expenses`_y × (1 − `NORM_TAX_RATE`) × (LN công ty mẹ_y ÷ LNST_y).
  Thuế suất mặc định 20% (thuế TNDN phổ thông). Nếu LNST_y ≤ 0 thì tỷ lệ công ty mẹ lấy bằng 1. ⚠️ Đây là xấp xỉ.
- `ebit_cot_loi_y` = LNTT_y − `net_other_income_expenses`_y + |chi phí lãi vay_y| (giữ cách gọi `EBIT_PROXY_VAS`).
- `ln_binh_quan` = trung bình `ln_cot_loi_me_y`; `ebit_binh_quan` = trung bình `ebit_cot_loi_y` trên các năm có đủ số liệu.
- **E/P chuẩn hoá** = `ln_binh_quan` ÷ vốn hoá hiện tại. **EBIT/TEV chuẩn hoá** = `ebit_binh_quan` ÷ TEV hiện tại (TEV giữ nguyên công thức V2).
- Dùng **tổng lợi nhuận ÷ vốn hoá**, không dùng EPS quá khứ. Lý do: ở Việt Nam chia cổ tức bằng cổ phiếu rất phổ biến, mà EPS quá khứ chưa điều chỉnh sẽ bị sai.
  Cái giá phải trả: mã phát hành thêm cổ phiếu lấy tiền sẽ trông đắt hơn thực tế, nên có cờ `PHAT_HANH_NHIEU` (mục 1C).
- Số năm: ≥ `NORM_MIN_YEARS_FULL` (5) → `DU_LICH_SU`; từ `NORM_MIN_YEARS` (3) đến 4 → `LICH_SU_NGAN`; < 3 → `THIEU_LICH_SU_CHUAN_HOA` (không xếp hạng).
- Thiếu một khoản (ví dụ không có `net_other_income_expenses`) thì năm đó coi như không có số liệu, không tự điền 0. Ghi lý do vào `coverage.csv`.

### 1B. Xếp hạng mới
1. Chỉ xét mã qua thanh khoản và qua đủ 6 cổng (như V2).
2. Loại mã có `ln_binh_quan` ≤ 0 hoặc `ebit_binh_quan` ≤ 0 (lý do `LN_BINH_QUAN_AM`).
3. Điểm rẻ = trung bình thứ hạng phần trăm của E/P chuẩn hoá và EBIT/TEV chuẩn hoá (cao hơn = rẻ hơn), xét trên toàn bộ mã đủ điều kiện.
4. Sàn tuyệt đối: P/E chuẩn hoá ≤ `RANK_MAX_NORM_PE` (mặc định 15) ⚠️. Mã đắt hơn mức này không vào danh sách chính, dù có rẻ hơn các mã khác.
5. Lấy theo điểm rẻ từ cao xuống, mỗi ngành (ICB cấp 3) tối đa `RANK_MAX_PER_INDUSTRY` mã (mặc định 3), tối đa `RANK_SHORTLIST_SIZE` mã (mặc định 25).
6. `suyt_lot.csv`: `RANK_NEAR_MISS_SIZE` mã kế tiếp (mặc định 15), mỗi mã có lý do: bị giới hạn ngành, vượt sàn P/E, trượt 1 cổng, hoặc lịch sử ngắn.
7. Chế độ `RANK_MODE: TTM_V2` giữ nguyên cách xếp hạng cũ (30% rẻ nhất, top 20 mỗi chỉ số), để `--replay` 29/10 vẫn ra đúng 28 mã.

### 1C. Cờ mới (chỉ cảnh báo, không loại mã)
| Cờ | Điều kiện mặc định |
|---|---|
| `DINH_CHU_KY` | biên LN gộp TTM > bình quân 5 năm × `FLAG_PEAK_MARGIN_MULTIPLE` (1,3) **và** cao hơn ít nhất `FLAG_PEAK_MARGIN_MIN_POINTS` (3 điểm %) |
| `LN_HIEN_TAI_GAP_BINH_QUAN` | LN công ty mẹ TTM > `ln_binh_quan` × `FLAG_TTM_VS_NORM_MULTIPLE` (2,0) |
| `DAY_CHU_KY` | biên LN gộp TTM < bình quân 5 năm ÷ 1,3 (thông tin: có thể đang ở đáy, rẻ hơn vẻ ngoài) |
| `PHAT_HANH_NHIEU` | vốn góp tăng > `FLAG_DILUTION_5Y` (30%) trong 5 năm **và** tổng tiền thu từ phát hành cổ phiếu (LCTT) > 0 |
| `LICH_SU_NGAN` | chỉ có 3–4 năm dữ liệu để tính bình quân |
| `NGANH_CHU_KY` | mã thuộc mã ngành ICB trong `CYCLICAL_ICB_CODES` |

Ví dụ trên dữ liệu 29/10: LN 4 quý so với LN bình quân là 1,6 lần ở nhiều mã, một phần vì doanh nghiệp tăng trưởng. Vì vậy `DINH_CHU_KY` dựa vào **biên lợi nhuận** (ít bị ảnh hưởng bởi tăng trưởng quy mô), còn ngưỡng LN đặt ở 2 lần.

### 1D. Ngành chu kỳ (mặc định, chủ dự án sửa được trong `config/screen.yaml`)
`CYCLICAL_ICB_CODES` (khớp tiền tố mã ICB của Vietcap): `0` (dầu khí), `1350` (hoá chất, gồm cao su và nhựa), `1730` (lâm nghiệp và giấy),
`1750` (kim loại, gồm thép), `2350` (xây dựng và vật liệu), `2773` (vận tải thuỷ), `3573` (nuôi trồng nông và hải sản), `8600` (bất động sản).

### 1E. Bảng ngành `nganh.csv`
Nhóm theo ICB cấp 3. Ngành có dưới `INDUSTRY_MIN_NAMES` (mặc định 4) mã đủ thanh khoản thì gộp lên ICB cấp 2 (ghi rõ trong cột `cap_nganh`).
Mỗi dòng: tên ngành, số mã thanh khoản, số mã qua 6 cổng, số mã trong danh sách, nhãn chu kỳ, P/E trung vị (4 quý), P/E trung vị (chuẩn hoá),
biên LN gộp trung vị TTM và bình quân 5 năm, tỷ lệ LN TTM ÷ LN bình quân (trung vị), ROE trung vị năm gần nhất, nợ vay/vốn chủ trung vị, và nhận xét tự động:
"LỢI NHUẬN CAO HƠN BÌNH THƯỜNG" (trung vị biên gộp TTM > bình quân × 1,2), "THẤP HƠN BÌNH THƯỜNG" (< ÷ 1,2) hoặc "BÌNH THƯỜNG".
⚠️ Bảng chỉ tính trên các mã đủ thanh khoản (khoảng 116 mã), không phải toàn thị trường (xem mục 6, câu 3).

### 1F. Đầu ra (thêm vào thư mục `runs/<ngày>/` của V2)
- `tom_tat.csv`: thêm cột P/E chuẩn hoá, EBIT/TEV chuẩn hoá, số năm dùng để tính bình quân, LN 4 quý ÷ LN bình quân, ngành ICB cấp 3,
  "rẻ hơn trung vị ngành %" (theo P/E chuẩn hoá) và nhãn chu kỳ. Vẫn giữ P/E và EBIT/TEV 4 quý để so sánh. Sắp xếp theo điểm rẻ.
- `suyt_lot.csv`, `nganh.csv` (mới); `lich_su_ngan.csv`: các mã không xếp hạng được vì thiếu lịch sử, có con số ước theo ngành để tham khảo.
- `chi_tiet.csv`: thêm từng năm `ln_cot_loi_me_y`, `ebit_cot_loi_y` và biên gộp để kiểm tra tay.

## 2. Data Rules
- Giữ nguyên AGENTS.md mục 3–5 và Data Rules của V2: không bịa số, mỗi dòng có `source`/`as_of`/`data_status`/`reject_reason`.
- Năm tài chính chỉ được dùng khi đã qua `available_from` (LAG_ANNUAL = 90 ngày) hoặc có ngày công bố xác minh.
- Dữ liệu năm lấy từ BCTC năm Vietcap đã tải (bộ nhớ đệm V2). Các khoản `net_other_income_expenses`, `gross_profit`, `net_sales` được thêm vào danh sách khoản cần giữ.
- Con số "ước theo ngành" luôn ghi `data_status = ESTIMATED_FROM_INDUSTRY` và không bao giờ vào xếp hạng.

## 3. Required Output Schema
Như mục 1F. Cập nhật `data_contract.md` cho `suyt_lot.csv`, `nganh.csv`, `lich_su_ngan.csv` và các cột mới. Không đổi file của V2 ngoài việc thêm cột.

## 4. Required Local Checks
- `py_compile` và `pytest` xanh, test chỉ dùng dữ liệu mẫu.
- Test riêng: bình quân bỏ "lợi nhuận khác"; số năm và nhãn lịch sử; giới hạn 3 mã/ngành; sàn P/E 15; gộp ngành nhỏ; từng cờ mới; mã có LN bình quân âm bị loại.
- `--replay` 29/10 với `RANK_MODE: TTM_V2` vẫn ra đúng 28 mã như cũ.
- Bảng so sánh danh sách V3 và V2 trên cùng dữ liệu 13/12 (mã nào vào, mã nào ra, vì sao), gửi chủ dự án cùng lần chạy thật.

## 5. Must NOT Include
- Không đổi 6 cổng, công thức TEV, E/P và EBIT/TEV 4 quý, hay ngưỡng thanh khoản.
- Không loại mã chỉ vì thuộc ngành chu kỳ. Nhãn và cờ chỉ để cảnh báo.
- Không dùng con số ước theo ngành để xếp hạng. Không thêm thư viện. Không backtest, không danh mục, không giao dịch.
- Không đưa UPCoM hay ngành tài chính vào.

## 6. OPEN QUESTIONS cho chủ dự án
1. Mỗi ngành tối đa **3 mã** trong danh sách chính, tổng tối đa **25 mã**, danh sách "suýt lọt" **15 mã**. Bạn muốn số khác không?
2. Mã dưới 3 năm dữ liệu: mặc định là **không xếp hạng**, chỉ hiện con số ước theo ngành trong `lich_su_ngan.csv` để tham khảo
   (đúng quy tắc không bịa số của dự án). Hay bạn muốn cho các mã này vào xếp hạng bằng con số ước, gắn cờ rõ ràng?
3. Bảng ngành chỉ dựa trên khoảng 116 mã đủ thanh khoản. Muốn bảng phản ánh toàn thị trường (khoảng 640 mã HOSE+HNX) thì phải tải thêm BCTC năm
   cho khoảng 520 mã. Lần đầu mất thêm khoảng 2–3 giờ, các lần sau gần như không mất gì nhờ bộ nhớ đệm. Có làm không? (đề xuất: có)
4. Sàn P/E chuẩn hoá 15 có hợp ý không?
5. Danh sách ngành chu kỳ ở mục 1D có cần thêm hoặc bớt ngành nào không (ví dụ điện, dệt may)?

## 7. Ghi chú triển khai (13/12/2026)
- Câu hỏi mục 6 dùng giá trị mặc định: 3 mã/ngành, 25 mã, 15 mã "suýt lọt", sàn P/E 15, mã dưới 3 năm không xếp hạng, bảng ngành lấy toàn thị trường, danh sách ngành chu kỳ như mục 1D.
- Theo yêu cầu của chủ dự án, nhãn ngành chu kỳ **không** được dùng trong xếp hạng (có test chứng minh). Các cờ liên quan chu kỳ được ghi vào cột riêng `boi_canh_chu_ky`, tách khỏi cột cờ đỏ `co_do`. Giới hạn số mã mỗi ngành áp dụng như nhau cho mọi ngành; đặt `RANK_MAX_PER_INDUSTRY: 0` để bỏ giới hạn.
- `PHAT_HANH_NHIEU` thêm điều kiện: tổng tiền thu từ phát hành trong 5 năm ≥ 10% vốn chủ năm gần nhất. Lý do: thử trên dữ liệu 29/10, điều kiện "tiền thu > 0" bắt cả những công ty tăng vốn chủ yếu bằng cổ phiếu thưởng và ESOP nhỏ (như FPT, REE).
- Điểm rẻ (phần trăm thứ hạng) tính trên mọi mã đủ thanh khoản có số liệu chuẩn hoá, kể cả mã trượt cổng, để việc một mã trượt cổng không làm thay đổi điểm của mã khác. Mã trượt **đúng 1** cổng có thể vào "suýt lọt", kèm tên cổng bị trượt.
- `--replay` luôn dùng `TTM_V2`, nên lần chạy 29/10 vẫn ra đúng 28 mã (test cũ vẫn đạt).
- Thử đầu-cuối trên dữ liệu đã lưu 29/10 (BCTC năm lấy từ bảng lưu trữ, chưa có "lợi nhuận khác" nên tạm coi bằng 0): ra 25 mã. Ví dụ DGC, VHC, HDG, TCM, VNM, SAB vào danh sách; POW, NVL, TV2, PVS rớt vì P/E bình quân 5 năm cao. ⚠️ Đây chỉ là kiểm tra cách chạy, không phải kết quả thật; kết quả thật cần lần chạy trên máy chủ dự án.

