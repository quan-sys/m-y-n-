# Báo cáo hiệu chỉnh theo nghiên cứu Việt Nam, và V3 trên nhóm mã rộng

Ngày: 23/12/2026. Spec: `docs/SPEC_HIEU_CHINH_VIET_NAM.md` (mục 2E cho phần sửa giá và vòng 2), `docs/SPEC_KIEM_CHUNG_QUA_KHU.md`.
Bản này **thay cho** bản viết sáng cùng ngày, vì bản đó dùng giá gốc bị sai.

## Kết luận

1. **Giá gốc đã lưu trong repo bị sai ở nhiều mã.** Mọi con số của V3 trong bản cũ và trong `docs/BAO_CAO_KIEM_CHUNG.md` cần đọc theo bảng dưới đây.
2. **H1 (M-Score loại 10% điểm cao nhất) đạt vòng 1** khi dùng giá đúng. Ba thay đổi còn lại vẫn không đạt.
3. **Vòng 2 không đủ mẫu**, nên H1 **chưa** được đưa vào bộ lọc. Giữ nguyên thông số V3.
4. Trên toàn bộ mã, V3 hơn rổ thanh khoản trước 2024 và kém rổ từ 2024. Thêm mã không làm đổi bức tranh này.

## Lỗi giá gốc

`data/price_history/2026-07-24/deadjusted_close.csv.gz` dựng ngược giá chưa điều chỉnh. So 3.252 điểm với giá đóng cửa CafeF:

| Độ tin cậy ghi trong file | Số điểm | Lệch trên 10% | Lệch trên 20% |
|---|---|---|---|
| OK | 1.929 | 1% | 0,5% |
| LOW | 1.323 | 57% | 36% |

Ví dụ PHR ngày 29/9/2023: 82,6 nghìn đồng, trong khi giá thật là 47,4. Vốn hóa sai làm P/E sai, nên danh sách chọn sai. File gốc không bị sửa,
bản chạy lại lấy giá đóng cửa thật gần mỗi ngày chọn (`src/kiem_chung/wide_archive.py`).

## V3 (4 cổng), giữ 12 tháng, 18 lần chọn, đơn vị điểm %

| Nhóm mã | Giai đoạn | Mã chọn mỗi lần | Mã trong rổ | So rổ | Số lần thắng rổ | So VN-Index | Số lần thắng VN-Index |
|---|---|---|---|---|---|---|---|
| 243 mã, giá sai (bản cũ) | trước 2024 | 22,7 | 158 | +12,8 | 12/12 | +21,5 | 10/12 |
| | từ 2024 | 23,5 | 158 | −2,1 | 2/6 | −18,9 | 1/6 |
| 243 mã, giá đúng | trước 2024 | 23,6 | 157 | +8,8 | 11/12 | +17,4 | 9/12 |
| | từ 2024 | 24,2 | 157 | −4,0 | 2/6 | −20,8 | 0/6 |
| Toàn bộ mã, giá đúng | trước 2024 | 24,6 | 191 | +12,3 | 11/12 | +18,3 | 9/12 |
| | từ 2024 | 24,7 | 168 | −3,4 | 2/6 | −21,8 | 0/6 |
| Chỉ mã mới, chưa từng xem | trước 2024 | 5,9 | 34 | +13,7 | 11/12 | +1,3 | 5/12 |
| | từ 2024 | 2,4 | 12 | −2,8 | 2/5 | −42,4 | 0/5 |

- Trong 397 mã tải thêm, chỉ 133 mã từng giao dịch khoảng 1,5 tỷ đồng/ngày tại ít nhất một ngày chọn. Phần còn lại quá ít giao dịch để vào bộ lọc.
- Trên nhóm mã mới, V3 vẫn hơn rổ cùng nhóm ở 11/12 lần trước 2024. Đây là bằng chứng tốt hơn trước, vì các mã này chưa ai xem khi thiết kế V3,
  nhưng trung bình chỉ 6 mã mỗi lần.
- Từ 2024 V3 thua VN-Index ở cả 6 lần. Rổ toàn bộ mã cũng thua khoảng 18 điểm %, tức phần lớn khoảng thua là của mặt bằng chung.

## Bốn thay đổi, vòng 1 chạy lại với giá đúng (243 mã)

Lợi nhuận 12 tháng của danh sách đã đổi trừ V3 gốc, sau khi bỏ mã tăng mạnh nhất, đơn vị điểm %. Đạt khi dương ở cả bốn ô và thắng ít nhất 60% số lần.

| Thay đổi | Trước 2024, nửa 1 / nửa 2 | Từ 2024, nửa 1 / nửa 2 | Số lần thắng | Kết luận | Bản cũ |
|---|---|---|---|---|---|
| H1: M-Score loại 10% điểm cao nhất | +2,6 / +0,9 | +10,5 / +4,6 | 78% | **Đạt** | Không đạt |
| H2: rẻ chỉ tính bằng E/P | +4,7 / −2,3 | +0,4 / −0,3 | 47% | Không đạt | Không đạt |
| H3: loại 1/3 mã xa đỉnh 52 tuần | +3,1 / −1,1 | +3,3 / +2,4 | 61% | Không đạt | Không đạt |
| H4: loại F-Score từ 4 trở xuống | +3,6 / −7,3 | −0,2 / +2,1 | 50% | Không đạt | Không đạt |

## Vòng 2 cho H1 (chỉ mã mới)

- Trước 2024: 7,3 mã mỗi lần, kém V3 gốc 1,4 điểm %. Từ 2024: 2,8 mã mỗi lần, các lần đo được thì danh sách trùng nhau.
- Cả hai giai đoạn dưới 10 mã mỗi lần, nên theo điều kiện chốt trước là **không đủ mẫu**: không đạt, cũng không phải bị bác bỏ.
- Trên toàn bộ mã, H1 hơn V3 gốc ở cả bốn ô và 72% số lần, nhưng phần lớn là 243 mã đã xem nên chỉ để tham khảo.
- H1 vẫn thua VN-Index từ 2024 khoảng 13 điểm % (V3 gốc thua 22).

**Đề xuất:** không đổi ngưỡng mặc định. Ghi song song danh sách H1 ở các lần chạy sau và chấm bằng kết quả thật.

## Kiểm riêng H3 trên giá 2010–2018

Bỏ một phần ba số mã xa đỉnh giúp rổ hơn 2,9 điểm % ở 2010–2014 (thắng 71% số lần) và 4,2 ở 2015–2018 (88%). Phần lọc thanh khoản của phép kiểm này
vẫn dùng giá gốc dựng lại, nên chỉ để tham khảo.

## Thiên lệch đã biết (Known biases)

- Chỉ gồm mã còn niêm yết ở HOSE/HNX vào 10/2026. Mã đã hủy niêm yết hoặc chuyển xuống UPCoM không có trong mẫu.
- BCTC là bản đã điều chỉnh. Ngày công bố lấy theo độ trễ 30 và 90 ngày.
- Chưa trừ phí và thuế. Các lần chọn chồng lấn nhau: từ 2024 chỉ có khoảng 2 giai đoạn 12 tháng độc lập.
- Số cổ phiếu của 243 mã cũ lấy theo BCTC năm cộng sự kiện chia tách, của mã mới lấy theo vốn góp cuối đúng quý chọn. Hai cách lệch nhau trên 10% ở
  khoảng 9% số điểm cuối năm.
- Mã không có giá đóng cửa thật tại ngày chọn được coi là không đủ thanh khoản, vì giao dịch dưới khoảng 1,5 tỷ đồng/ngày.
- Lỗi giá được phát hiện khi đối chiếu nguồn mới, trước khi biết nó làm đổi kết quả của H1. Nhưng H1 vẫn là một trong bốn phép thử trên dữ liệu đã xem
  nhiều lần, nên có thể đạt do may.
