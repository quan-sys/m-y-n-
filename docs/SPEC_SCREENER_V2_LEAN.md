# SPEC SCREENER V2 — Bộ lọc gọn, chạy một lệnh (bước 1–4)

Trạng thái: **ĐÃ DUYỆT 13/12/2026** (chủ dự án chọn "Duyệt cả spec, kể cả dọn repo"). Ghi chú triển khai ở mục 7.
Ngày: 13/12/2026. Gốc so sánh: `main` @ `1d9a35f` (cùng commit với lần chạy 29/10/2026).

## 0. Giải thích ngắn bằng tiếng Việt đời thường

**Mục tiêu.** Dự án không còn dùng để tự động đầu tư nữa, chỉ dùng để *lọc ra danh sách mã đáng nghiên cứu*.
Spec này biến phần lọc thành một công cụ chạy bằng **một lệnh**, dữ liệu **luôn mới**, lọc thanh khoản **hợp lý hơn**,
và **gắn cờ đỏ** cho những con số đáng nghi, để chủ dự án không mất thời gian nghiên cứu một mã chỉ vì dữ liệu sai.

**Đầu vào.** Danh sách mã HOSE + HNX (không gồm ngân hàng, bảo hiểm, chứng khoán), giá/khối lượng 20 phiên gần nhất,
BCTC quý và năm (KQKD, CĐKT, **và lưu chuyển tiền tệ**) từ vnstock (VCI), số cổ phiếu từ KBS.

**Quy trình.**
1. Lấy danh sách mã → loại UPCoM, tài chính, IDC (như cũ).
2. Lọc thanh khoản bằng **giá trị giao dịch trung vị 20 phiên** (không còn dùng 1 phiên).
3. Với mã qua thanh khoản: tải BCTC, nhưng **chỉ tải lại khi có khả năng có quý mới** (dùng bộ nhớ đệm).
4. Tính lại 6 cổng chất lượng trên dữ liệu năm **mới tải** (ghép với lịch sử cũ đã lưu để đủ số năm).
5. Tính E/P và EBIT/TEV, xếp hạng **đúng như công thức hiện tại** (30% rẻ nhất, tối đa 20 mã/chỉ số).
6. Gắn cờ đỏ kiểm tra số liệu. Cờ đỏ **không loại mã**, chỉ cảnh báo.
7. Xuất một bảng tóm tắt tiếng Việt, mỗi mã một dòng, mở được bằng Excel, kèm so sánh mã mới vào/rớt ra với lần chạy trước.

**Ví dụ.** Lần 29/10, PNJ ra P/E khoảng 3,4 và lọt top 2. Kiểm tra lại dữ liệu thô thì số cổ phiếu khớp vốn góp (5.119 tỷ ÷ 10.000 đ ≈ 511,9 triệu),
nhưng giá đã giảm từ 63.030 đ (29/10/2025) xuống 16.050 đ (29/10/2026), và quý 2/2026 lỗ 739 tỷ. P/E thấp chỉ vì lợi nhuận 4 quý
vẫn còn ba quý lãi lớn trước đó. Với spec này PNJ vẫn hiện trong danh sách, nhưng có cờ `PE_RAT_THAP`, `QUY_GAN_NHAT_LO` và `GIA_GIAM_MANH_12T`,
nên bạn biết ngay đây là mã "rẻ vì có chuyện", phải hiểu chuyện gì trước.

**Không làm trong spec này.** Không đổi công thức định giá hay 6 cổng, không thêm cách chấm điểm mới, không backtest,
không thêm thư viện, không giao dịch. Các bước 5–7 trong đề xuất (chấm điểm mới, E/P chu kỳ 5 năm, Excel đẹp) để spec sau.

**Rủi ro tài chính.** Cờ đỏ dùng ngưỡng ước lượng (⚠️), có thể bắn nhầm hoặc bỏ sót. Danh sách lọc vẫn chỉ là điểm bắt đầu nghiên cứu, không phải khuyến nghị mua.

## 1. Scope

### 1A. Thu gọn repository (cần chủ dự án duyệt riêng vì có di chuyển file — AGENTS.md mục 8)
- Gắn tag `archive/quant-full-2026-12` vào `1d9a35f` để giữ nguyên toàn bộ hệ thống cũ, lấy lại được bất cứ lúc nào.
- Di chuyển (không xoá) các phần không phục vụ việc lọc sang `archive/`:
  theo dõi ngành tuần (`src/weekly.py`, script weekly/driver/AI package), danh mục và backtest
  (`src/backtest/` trừ `eligibility.py`, Sprint 7, 8, 9-5A/B, forward test, benchmark), các script probe/investigate/audit một lần,
  và test đi kèm. Danh sách chính xác từng file sẽ nằm trong PR để duyệt.
- Giữ: `src/data/`, `src/universe.py`, công thức định giá Sprint 5/9-3, ranking 9-4A, 6 cổng 9-4C, chọn mã 9-5A, `eligibility.py`, test của các phần này.
- Đưa các script của lần chạy 29/10 (hiện chỉ có trong file zip) vào repo ở `archive/runs/2026-10-29/` để lưu vết.

### 1B. Một lệnh, một cấu hình
- `scripts/screen.py` — chạy toàn bộ quy trình ở mục 0.
- `config/screen.yaml` — mọi ngưỡng của bộ lọc mới (thanh khoản, cờ đỏ, sàn, mã loại trừ). Tham số model cũ vẫn ở `config/screener.yaml`, không đổi.
- Kết quả mỗi lần chạy ở `runs/YYYY-MM-DD/`, không ghi đè lần trước.

### 1C. Dữ liệu luôn mới, có bộ nhớ đệm
- Mỗi lần chạy tải: KQKD, CĐKT, LCTT theo quý; KQKD, CĐKT, LCTT theo năm; hồ sơ công ty (số cổ phiếu); lịch sử giá 12 tháng.
- Bộ nhớ đệm theo mã + loại báo cáo. BCTC chỉ tải lại khi: chưa có quý kỳ vọng mới nhất (theo LAG_QUARTER=30 / LAG_ANNUAL=90),
  hoặc bản đệm cũ hơn `statement_max_age_days` (mặc định 30). Giá luôn tải mới.
- Lịch sử năm mới tải được ghép với `data/fundamentals/annual_pit/` đã lưu; năm trùng thì dùng bản mới và ghi lại chênh lệch (restate) vào `restatements.csv`.
- Giữ nhịp gọi 6 giây/lần như hiện tại, không vượt giới hạn nguồn, không đổi danh tính.

### 1D. Thanh khoản 20 phiên
- `gtgd_trung_vi_20p` = trung vị (close × volume × 1000) của 20 phiên gần nhất. Loại nếu < `min_median_value_20d_vnd` (mặc định 3.000.000.000, bằng ngưỡng overlay 29/10).
- Loại nếu số phiên có giao dịch trong 20 phiên < `min_active_sessions_20d` (mặc định 15).
- Lọc thanh khoản **trước** khi tải BCTC để tiết kiệm thời gian. Mã bị loại vẫn có trong `coverage.csv` với lý do.

### 1E. Cờ đỏ kiểm tra số liệu (không loại mã)
Mỗi cờ có ngưỡng trong `config/screen.yaml` (⚠️ ngưỡng khởi điểm, chỉnh sau khi xem vài lần chạy):

| Cờ | Điều kiện mặc định |
|---|---|
| `PE_RAT_THAP` | E/P > 0,25 (P/E < 4) |
| `SO_CP_LECH_VON_DIEU_LE` | số cổ phiếu KBS lệch > 10% so với vốn góp chủ sở hữu ÷ 10.000 đ |
| `LOI_NHUAN_DOT_BIEN` | LN TTM công ty mẹ > 2 lần LN TTM cùng kỳ năm trước |
| `LAI_NGOAI_CORE_CAO` | (doanh thu tài chính + lợi nhuận khác) TTM > 50% LNTT TTM |
| `DONG_TIEN_YEU` | CFO TTM < 0,5 × LNST TTM (LCTT quý là lũy kế, tính TTM đúng cách, không cộng YTD chồng nhau) |
| `QUY_GAN_NHAT_LO` | LN công ty mẹ của quý mới nhất âm |
| `GIA_GIAM_MANH_12T` | giá hiện tại thấp hơn 50% so với 12 tháng trước (giá đã điều chỉnh) |
| `QUY_CU` | dùng quý cũ hơn quý kỳ vọng mới nhất |
| `GIA_LECH_DON_VI` | giá bảng điện ÷ (close lịch sử × 1000) ngoài khoảng 0,8–1,25 |
| `THIEU_LICH_SU` | một cổng chất lượng không đủ số năm để chấm |

### 1F. Đầu ra
- `tom_tat.csv` (UTF-8 có BOM để Excel đọc đúng tiếng Việt), mỗi mã trong shortlist một dòng, khoảng 15 cột:
  mã, sàn, ngành, giá, P/E, EBIT/TEV, lọt theo chỉ số nào, quý dữ liệu, F-Score, GTGD trung vị 20 phiên, CFO/LNST, các cờ đỏ, trạng thái so với lần trước (MỚI / GIỮ).
- `rot_ra.csv`: mã có ở lần trước nhưng lần này không có, kèm lý do.
- `chi_tiet.csv`: đủ cột kỹ thuật như `shortlist.csv` cũ để kiểm tra.
- `coverage.csv`: mọi mã đã quét, mỗi mã một lý do loại.

## 2. Data Rules
- Giữ nguyên toàn bộ AGENTS.md mục 3–5: không bịa số, thiếu là `MISSING_DATA`, mỗi dòng có `source`, `as_of`, `data_status`, `reject_reason`.
- Không dùng `ratio()`. Giá lịch sử ×1000 đúng một lần.
- Không trừ đầu tư ngắn hạn khỏi TEV, không dùng tổng nợ làm nợ vay, E/P dùng LN công ty mẹ, EBIT gọi là `EBIT_PROXY_VAS`.
- Tôn trọng `available_from`; quý chưa qua LAG và chưa có ngày công bố xác minh thì chưa dùng.
- Cờ đỏ không bao giờ sửa số; chỉ thêm cảnh báo.

## 3. Required Output Schema
Như mục 1F. `data_contract.md` được cập nhật cho 4 file mới. Không đổi schema `universe.csv`, `universe_rejects.csv`.

## 4. Required Local Checks
- `python -m py_compile` trên mọi file sửa; `pytest` xanh (test chỉ dùng fixture, không gọi API thật).
- Test riêng cho: trung vị thanh khoản, quyết định có tải lại BCTC hay không, TTM của LCTT lũy kế, từng cờ đỏ, ×1000 đơn vị giá.
- **Test đối chiếu:** chạy logic mới ở chế độ ngoại tuyến trên dữ liệu đã lưu của 29/10 (thanh khoản 1 phiên, dữ liệu năm cũ) phải ra đúng 28 mã như cũ. Điều này chứng minh việc thu gọn không làm sai công thức.
- Smoke test trên API thật cho phần tải LCTT và bộ nhớ đệm (chạy riêng, không nằm trong pytest).
- Một lần chạy thật toàn bộ, báo cáo số mã ở từng bước và so sánh với 29/10.

## 5. Must NOT Include
- Không đổi công thức E/P, EBIT/TEV, STA, SNOA, M-Score, distress, F-Score, Franchise, hay ngưỡng trong `config/screener.yaml`.
- Không thêm cách chấm điểm, không bỏ quy tắc 30% rẻ nhất / top 20 (để spec sau).
- Không thêm hoặc nâng thư viện. Không xoá file (chỉ di chuyển sang `archive/`, sau khi được duyệt).
- Không backtest, không danh mục, không giao dịch, không đặt lệnh.
- Không đưa UPCoM hay ngành tài chính vào.

## 6. OPEN QUESTIONS cho chủ dự án
1. Duyệt việc di chuyển phần không dùng sang `archive/` (mục 1A)? Nếu không, bộ lọc mới vẫn làm được, chỉ là repo vẫn rối.
2. Ngưỡng thanh khoản trung vị 20 phiên 3 tỷ đồng/ngày có đúng ý không?
3. ❓ Nguồn vnstock miễn phí chỉ trả 4 kỳ gần nhất. Cổng Franchise cần khoảng 7 năm; spec này ghép với lịch sử đã lưu. Muốn có lịch sử dài hơn về lâu dài thì cần xem gói trả phí của vnstock hoặc nguồn khác (chưa kiểm tra).

## 7. Ghi chú triển khai (13/12/2026)
- Lưu trữ dùng **nhánh** `archive/quant-full-2026-12` thay cho tag, vì môi trường đẩy code không cho tạo tag. Nội dung như nhau.
- Một số script Sprint 6/7/9 vẫn nằm trong `scripts/` vì công thức cổng và xếp hạng được import từ đó (không viết lại công thức).
- `DONG_TIEN_YEU` dùng CFO và LNST của **năm tài chính gần nhất đã công bố** thay vì TTM: nguồn miễn phí chỉ trả 4 quý và LCTT quý là lũy kế, nên TTM chính xác cần nhiều kỳ hơn.
- `GIA_LECH_DON_VI` kiểm tra giá có nằm trong khoảng hợp lý (1.000 – 2.000.000 đ) thay vì so với bảng điện, vì bộ lọc mới không gọi bảng điện.
- Chế độ `--replay` tính lại một lần chạy đã lưu; mặc định dùng đúng quy tắc thanh khoản 1 phiên cũ để đối chiếu. Kết quả 29/10: 28/28 mã, cùng thứ tự, cùng E/P và EBIT/TEV.
- ❓ `vnstock`/`vnai` không có trên PyPI tại thời điểm triển khai; chưa chạy được smoke test trên API thật từ môi trường triển khai. Lần chạy thật đầu tiên phải trên máy chủ dự án.
- **Nguồn dữ liệu (13/12/2026, chủ dự án chọn):** vnstock bản cũ đã ngừng hoạt động (10/11/2026), bản 6 cần khoá API của công ty chứng khoán. Bộ lọc đọc thẳng dữ liệu công khai trên web của Vietcap (BCTC, ngành ICB) và KBS (danh sách mã, giá ngày, số cổ phiếu), cùng nơi vnstock 4 từng đọc (`src/screen/direct_client.py`). ⚠️ Đây không phải API mở chính thức, có thể đổi bất kỳ lúc nào. Kiểm tra sống: `python scripts/smoke_direct_sources.py`.
