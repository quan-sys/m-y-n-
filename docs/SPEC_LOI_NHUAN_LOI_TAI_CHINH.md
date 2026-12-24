# SPEC: Bỏ thu nhập tài chính ngoài tiền gửi khỏi lợi nhuận lõi

Trạng thái: **ĐÃ DUYỆT 24/12/2026** (chủ dự án chọn "Giữ lãi tiền gửi, bỏ phần vượt"). Ngày: 24/12/2026. Gốc: `main` @ `ddbff80`.
Sửa công thức mục 1A của `docs/SPEC_SCREENER_V3_CHU_KY.md`. Đây là sửa lỗi định nghĩa, không phải dò thông số theo lợi nhuận quá khứ.

## 0. Giải thích ngắn

**Lỗi.** V3 chỉ bỏ dòng "thu nhập khác". Lãi cho vay, lãi bán khoản đầu tư, cổ tức nằm ở dòng "doanh thu hoạt động tài chính",
nên vẫn được tính như lợi nhuận kinh doanh.

**Ví dụ ✅ TIG** (BCTC năm Vietcap, tỷ đồng):

| Năm | Lãi trước thuế | Doanh thu tài chính | Tiền + đầu tư ngắn hạn cuối năm |
|---|---|---|---|
| 2021 | 262,0 | 179,4 | 540,2 |
| 2022 | 275,9 | 195,4 | 441,7 |
| 2023 | 284,1 | 177,7 | 520,3 |
| 2024 | 237,8 | 120,5 | 535,0 |
| 2025 | 104,8 | 65,1 | 512,8 |

Năm 2022, 195,4 tỷ trên 441,7 tỷ tiền là 44%. Tiền gửi ngân hàng không thể sinh lãi như vậy, nên phần lớn đến từ nguồn khác.
❓ Nguồn cụ thể (lãi cho vay, bán khoản đầu tư hay hợp tác kinh doanh) phải đọc thuyết minh BCTC mới biết; chưa đọc.
⚠️ Khoản này lặp lại nhiều năm, nên gọi đúng là "ngoài kinh doanh chính", không hẳn "một lần".

**Cách sửa.** Giữ lại phần lãi mà tiền mặt có thể sinh ra (5%/năm). Phần vượt bị bỏ khỏi lợi nhuận lõi.

**Lỗi thứ hai cùng chỗ.** EBIT/TEV đã trừ tiền mặt khỏi mẫu số (TEV), nhưng tử số vẫn chứa lãi của số tiền đó, nên công ty nhiều tiền
được tính lợi hai lần. Vì vậy EBIT lõi bỏ toàn bộ thu nhập tài chính ròng, kể cả lãi tiền gửi.

## 1. Scope

### 1A. Công thức (thay `ln_cot_loi_me_y` và `ebit_cot_loi_y`)
⚠️ Công thức mới, chưa có trong THE PLAN. Duyệt spec này là duyệt đúng công thức dưới đây.
- `chi_phi_tc_khac_y` = max(|`financial_expenses`_y| − |`interest_expenses`_y|, 0)
- `tc_rong_y` = `financial_income`_y − `chi_phi_tc_khac_y`
- `lai_tien_gui_toi_da_y` = `NORM_CASH_YIELD_CAP` × (`cash_and_cash_equivalents`_y + `short_term_investments`_y), số cuối năm y
- `bo_khoi_ln_y` = max(`tc_rong_y` − `lai_tien_gui_toi_da_y`, 0)
- `ln_cot_loi_me_y` = LN công ty mẹ_y − (`net_other_income_expenses`_y + `bo_khoi_ln_y`) × (1 − `NORM_TAX_RATE`) × (LN công ty mẹ_y ÷ LNST_y).
  LNST_y ≤ 0 thì tỷ lệ bằng 1, như cũ.
- `ebit_cot_loi_y` = LNTT_y − `net_other_income_expenses`_y + |chi phí lãi vay_y| − max(`tc_rong_y`, 0)
- **Chỉ bớt, không cộng thêm.** Nếu lỗ tài chính ròng (lỗ tỷ giá, dự phòng đầu tư) thì giữ nguyên khoản lỗ, để không mã nào bỗng rẻ đi vì bước này.
- Lãi công ty liên kết giữ nguyên trong cả hai con số.
- Năm nào thiếu một trong bốn khoản mới thì coi như không có số liệu, không điền 0 (luật cũ của V3).

Kiểm tay TIG 2022 (tỷ): trần 5% × 441,7 = 22,1; bỏ 195,4 − 22,1 = 173,3; LN = 227,2 − (−0,8 + 173,3) × 0,8 × (227,2 ÷ 221,3) ≈ 85,5.
EBIT = 275,9 + 0,8 + 8,0 − 195,4 = 89,3.

### 1B. Cấu hình (`config/screen.yaml`, ghi lý do vào CHANGELOG)
- `NORM_FINANCIAL_INCOME`: `TRAN_TIEN_GUI` (mới, mặc định) hoặc `GIU_NGUYEN` (công thức V3 cũ).
- `NORM_CASH_YIELD_CAP`: 0.05 ⚠️ ước lượng, không phải số đo. Mục 2 cho thấy 4%, 5%, 6% và 8% ra cùng 25 mã.

### 1C. Phần kiểm chứng quá khứ
Dữ liệu năm đã lưu trong repo không có dòng `financial_income`. `src/kiem_chung/` vì vậy phải đặt rõ `GIU_NGUYEN`, để các báo cáo cũ
chạy lại vẫn ra đúng số cũ. ⚠️ Nghĩa là bản sửa này **không** được kiểm chứng trên quá khứ trong spec này.

### 1D. Phần bị ảnh hưởng theo
P/E bình quân, EBIT/TEV bình quân, cột "LN 4 quý gấp bình quân", cờ `LN_HIEN_TAI_GAP_BINH_QUAN` (sẽ bật nhiều hơn vì mẫu số nhỏ đi),
biên ròng và P/E trung vị trong `nganh.csv`, con số ước trong `lich_su_ngan.csv`.

## 2. Thử trước trên số thật

Giá, vốn hoá, TEV và cổng chất lượng: lần chạy đã lưu `archive/runs/2026-10-29`. BCTC năm 2021–2025: tải từ Vietcap ngày 24/12/2026 cho cả 128 mã.
Xếp hạng bằng đúng hàm `rank_normalized` của V3. ⚠️ Đây là danh sách ngày 29/10, không phải lần chạy 13/12 (TIG hạng 2), vì kết quả 13/12 chỉ có
trên máy chủ dự án. TIG đứng thứ 4 trong lần thử này.

| Cách | Vào | Ra | TIG |
|---|---|---|---|
| Hiện tại | | | thứ 4, P/E bình quân 5,4, EBIT/TEV 12,1% |
| **Đề xuất: trần tiền gửi 5%** | TNG, ANV, DXS | SIP, MSH, VNM | thứ 25 (cuối), P/E 9,9, EBIT/TEV 5,8% |
| Bỏ hết thu nhập tài chính | TNG, ANV, DXS, VGC, SZC | TIG, AAA, MSH, SAB, SIP, VNM | bị loại |

- SIP, MSH, VNM ra vì ngành đã đủ 3 mã có điểm cao hơn, không phải vì trượt sàn P/E 15.
- Cách "bỏ hết" mạnh tay hơn nhưng phạt oan công ty nhiều tiền thật: SAB có khoảng 19.000 tỷ tiền và đầu tư ngắn hạn, mà P/E bị đẩy từ 12,5 lên trên 15.
- Không mã nào trong 128 mã có P/E bình quân rẻ đi vì bản sửa.
- HHS: P/E bình quân 4,4 → 15,8.

**Còn lại sau khi sửa.** TIG vẫn nằm cuối danh sách. LN 4 quý của TIG (34,8 tỷ) thấp hơn nhiều so với bình quân; đó là vấn đề khác, không xử lý ở đây.

## 3. Data Rules
- Giữ AGENTS.md mục 3 và Data Rules của V3, gồm `available_from`.
- Thêm `financial_income`, `financial_expenses` (KQKD) và `cash_and_cash_equivalents`, `short_term_investments` (CĐKT) vào danh sách khoản cần giữ.
  Các dòng này đã có trong BCTC năm bộ lọc đang tải, nên không thêm lượt tải nào.

## 4. Required Output Schema
- `chi_tiet.csv`, `dinh_gia_tat_ca.csv` thêm `norm_financial_removed_avg` (bình quân `bo_khoi_ln_y`, đồng) và `norm_financial_removed_share`
  (tổng `bo_khoi_ln_y` ÷ tổng LNTT các năm dùng; trống nếu tổng LNTT ≤ 0).
- `norm_detail` ghi thêm phần bị bỏ mỗi năm. `run_summary.json` ghi `norm_financial_income` và `norm_cash_yield_cap`. Cập nhật `data_contract.md`.
- `tom_tat.csv` không đổi cột.

## 5. Required Local Checks
- Test tính tay: TIG 2022 ở mục 1A; dưới trần thì LN không đổi; lỗ tài chính ròng thì không cộng thêm; |lãi vay| > |chi phí tài chính|; thiếu khoản thì bỏ năm đó.
- `GIU_NGUYEN` ra đúng số V3 cũ; `--replay` 29/10 vẫn ra 28 mã; kiểm chứng quá khứ không đổi số.
- `py_compile`, `pytest` xanh. Lặp lại bảng mục 2 bằng code thật.

## 6. Must NOT Include
- Không đổi 6 cổng, TEV, E/P và EBIT/TEV 4 quý, sàn P/E, giới hạn ngành, ngưỡng thanh khoản.
- Không viết luật riêng cho TIG. Không dò `NORM_CASH_YIELD_CAP` theo lợi nhuận quá khứ. Không thêm thư viện.
- Không thêm phần lưu danh sách để chấm điểm sau (việc riêng).

## 7. Quyết định
Chủ dự án chọn "trần tiền gửi 5%", không chọn "bỏ hết thu nhập tài chính" (24/12/2026).
