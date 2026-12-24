# Báo cáo hiệu chỉnh theo nghiên cứu Việt Nam, vòng 1

Ngày: 23/12/2026. Spec: `docs/SPEC_HIEU_CHINH_VIET_NAM.md`. Lệnh: `python scripts/hieu_chinh.py`.
Điều kiện đạt và code được lưu ở commit `08667ba`, trước khi xem kết quả.

## Kết luận

**Không thay đổi nào đạt. Giữ nguyên thông số của V3, không chạy vòng 2 và không chạy bản gộp.** Theo spec, không sửa phương án rồi thử lại.

## Kết quả

Số trong bảng là lợi nhuận 12 tháng của danh sách đã đổi trừ danh sách V3 gốc, sau khi bỏ mã tăng mạnh nhất mỗi danh sách, đơn vị điểm %.
18 lần chọn, từ 31/3/2021 đến 30/6/2025. Muốn đạt phải dương ở cả bốn ô và thắng ít nhất 60% số lần.

| Thay đổi | Trước 2024, nửa 1 | Trước 2024, nửa 2 | Từ 2024, nửa 1 | Từ 2024, nửa 2 | Số lần thắng | Kết luận |
|---|---|---|---|---|---|---|
| H1: M-Score loại 10% điểm cao nhất | −3,1 | +0,4 | +5,6 | +5,6 | 67% | Không đạt |
| H2: rẻ chỉ tính bằng E/P | −1,0 | −1,5 | −0,1 | −1,6 | 53% | Không đạt |
| H3: loại 1/3 mã xa đỉnh 52 tuần | −4,7 | −2,2 | +2,7 | +1,1 | 50% | Không đạt |
| H4: loại F-Score từ 4 trở xuống | +0,9 | −7,5 | +1,0 | +0,1 | 50% | Không đạt |

**Danh sách đầy đủ, không bỏ mã nào, so với rổ thanh khoản và VN-Index (điểm %):**

| Danh sách | Mã mỗi lần | Trước 2024, so rổ | Từ 2024, so rổ | Trước 2024, so VN-Index | Từ 2024, so VN-Index |
|---|---|---|---|---|---|
| V3 gốc | 22,9 | +12,8 | −2,1 | +21,5 | −18,9 |
| H1 | 24,4 | +10,8 | +2,3 | +19,6 | −14,5 |
| H2 | 22,9 | +12,1 | −2,9 | +20,8 | −19,7 |
| H3 | 19,6 | +8,7 | +4,6 | +17,5 | −12,2 |
| H4 | 19,3 | +8,9 | +1,9 | +17,6 | −14,9 |

## Đọc kết quả

- **H1 trượt sát nhất.** Ô bị âm do một lần chọn, 31/3/2021: H1 đẩy FRT, HAH và DPG ra ngoài, ba mã sau đó lãi từ 247% đến 395% trong 12 tháng. Bỏ lần này
  thì cả bốn ô đều dương. Đây là quan sát sau khi xem kết quả, nên **không** dùng để đổi kết luận.
- **H3 đúng trên cả thị trường ở giai đoạn cũ, nhưng không giúp V3.** Trên giá 2010–2018, chưa ai xem trước, bỏ một phần ba số mã xa đỉnh
  giúp rổ hơn 2,9 điểm % ở 2010–2014 (thắng 71% số lần) và 4,2 điểm % ở 2015–2018 (thắng 88%). Trên rổ 2021–2025 tác dụng gần bằng 0:
  −0,2 điểm % trước 2024 và +1,0 từ 2024.
- **H1, H3, H4 đều giúp từ 2024 nhưng phần lớn làm hại trước 2024.** Nếu chỉ nhìn giai đoạn gần đây thì dễ tưởng cả ba đều tốt.
- **Đổi ngưỡng không chữa được khoảng thua VN-Index từ 2024.** Mọi phương án vẫn thua từ 12 đến 20 điểm %. Rổ thanh khoản cũng thua 16,8, nên phần
  lớn khoảng thua là do VN-Index tăng nhiều hơn mặt bằng các mã trong mẫu, không phải do V3 chọn kém hơn rổ.

## Thiên lệch đã biết (Known biases)

- Chỉ 243 mã còn sống và đủ thanh khoản vào tháng 7/2026. Mã đã hủy niêm yết hoặc teo thanh khoản không có trong mẫu.
- BCTC là bản đã điều chỉnh, không phải bản công bố lần đầu. Ngày công bố lấy theo độ trễ 30 và 90 ngày.
- Chưa trừ phí và thuế. Các lần chọn cách nhau 3 tháng nhưng giữ 12 tháng nên chồng lấn: từ 2024 chỉ có khoảng 2 giai đoạn độc lập.
- Kết quả của M-Score, E/P và F-Score trên cùng 243 mã đã được xem một phần trước khi viết spec.
- Phân ngành là phân ngành hiện tại. Giá chưa điều chỉnh giai đoạn cũ được suy ngược, độ tin cậy thấp, chỉ dùng để lọc thanh khoản.
- Không đạt nghĩa là **chưa đủ bằng chứng để đổi**, không phải chứng minh thay đổi đó vô dụng: 18 lần chọn là mẫu nhỏ.
