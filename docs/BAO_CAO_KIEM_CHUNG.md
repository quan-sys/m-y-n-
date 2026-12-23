# Báo cáo kiểm chứng quá khứ (SƠ BỘ, 23/12/2026)

> ⚠️ **Đính chính 23/12/2026:** báo cáo này dùng giá gốc dựng lại, bị sai ở nhiều mã. Kết quả chạy lại với giá đóng cửa thật nằm ở
> `docs/BAO_CAO_HIEU_CHINH.md`: V3 so rổ là +8,8 điểm % trước 2024 (không phải +12,8) và −4,0 từ 2024 (không phải −2,1).
> Bảng tín hiệu và bảng thời điểm chạm đáy ở dưới **chưa** được chạy lại.

Chạy lại bộ lọc ở cuối 25 quý (31/3/2020 đến 31/3/2026) bằng dữ liệu đã công bố lúc đó, rồi xem giá và lợi nhuận sau đó.
Nguồn: dữ liệu thật đã lưu trong repo, 243 mã phi tài chính, giá đến 22/7/2026. Lệnh: `python scripts/kiem_chung.py`.
Đây là lượt sơ bộ. Lượt đầy đủ (khoảng 640 mã, giá mới) cần chạy trên máy chủ dự án.

## Kết luận ngắn

1. **Chưa thấy lợi thế từ 2024 trở đi.** Danh sách V3 giữ 12 tháng kém VN-Index trung bình 18,9 điểm %, chỉ thắng 1 trong 6 lần.
   Trước 2024 thì ngược lại: hơn 21,5 điểm %, thắng 10 trong 12 lần.
2. **Vấn đề "tới muộn" có thật, nhưng đúng hơn là "mua quá sớm".** 44% lượt chọn của V3 rơi vào lúc lợi nhuận còn giảm thêm ít nhất
   3 quý. Nhóm này chiếm một nửa số lượt thua VN-Index.
3. **Hai tín hiệu dự định cho V4 chưa chứng minh được tác dụng.** "Lợi nhuận quay đầu" làm kết quả kém đi. "Giá ngừng giảm" trông
   tốt hơn, nhưng phần tốt hơn đến từ đúng một mã (GEE tăng 828%). Bỏ GEE ra thì không còn.

## Bảng 1. Bộ lọc có lợi thế không? (giữ 12 tháng)

"Rổ" là trung bình mọi mã đủ thanh khoản cùng ngày. So với rổ công bằng hơn, vì cả 243 mã đều là mã còn sống đến 2026.

| Danh sách | Giai đoạn | Số lần chọn | Hơn VN-Index, trung bình | Trung vị | Số lần thắng VN-Index | Lần tệ nhất | Hơn rổ, trung bình | Số lần thắng rổ |
|---|---|---|---|---|---|---|---|---|
| V3 (4 cổng) | trước 2024 | 12 | +21,5 | +9,5 | 10/12 | −8,9 | +12,8 | 12/12 |
| V3 (4 cổng) | từ 2024 | 6 | −18,9 | −19,1 | 1/6 | −38,3 | −2,1 | 2/6 |
| V2 (4 cổng) | trước 2024 | 16 | +27,8 | +23,6 | 12/16 | −24,3 | +7,9 | 10/16 |
| V2 (4 cổng) | từ 2024 | 6 | −8,2 | −11,7 | 2/6 | −35,7 | +8,6 | 3/6 |
| V3 (đủ 6 cổng) | từ 2024 | 6 | −25,5 | −27,7 | 1/6 | −47,9 | −8,7 | 1/6 |
| V2 (đủ 6 cổng) | từ 2024 | 6 | −14,1 | −11,7 | 1/6 | −35,7 | +2,7 | 3/6 |

Đơn vị: điểm %. "Đủ 6 cổng" là đúng bộ lọc thật, nhưng chỉ dựng lại được từ 2024 vì cổng Franchise cần 7 năm BCTC (spec mục 7B).

- Từ 2024 chính cái rổ cũng kém VN-Index 16,8 điểm %. Phần lớn mức thua là do cổ phiếu phi tài chính nói chung đi sau chỉ số,
  phần do bộ lọc nhỏ hơn: V3 kém rổ 2,1 điểm %.
- V3 không tốt hơn V2 từ 2024. Mẫu quá nhỏ để nói bản nào hơn.

## Bảng 2. "Tới muộn" đến mức nào? (V3, 4 cổng, 413 lượt chọn)

| Lúc chọn | Tỷ trọng | Trung bình 12 tháng so với VN-Index | Trung vị | Tỷ lệ thua VN-Index | Tỷ trọng trong các lượt thua |
|---|---|---|---|---|---|
| Lợi nhuận đã qua đáy | 26% | +25,0 | +4,2 | 48% | 23% |
| Trước đáy 1–2 quý | 29% | +12,8 | 0,0 | 50% | 27% |
| Trước đáy từ 3 quý | 44% | −2,8 | −8,4 | 61% | 50% |

- Cả rổ cũng có 39% mã đang trước đáy từ 3 quý. Bộ lọc chọn trúng nhóm này **nhiều hơn một chút** so với chọn bừa.
- Thứ tự ba nhóm giống nhau ở cả hai giai đoạn. Từ 2024: +2,5, −24,9 và −35,2 điểm %.
- Về giá: ngày chọn cách đáy 12 tháng trung vị 8,5 tháng (rổ: 8,7). Sau khi chọn, giá còn giảm thêm trung vị khoảng 20% trước khi hết 12 tháng.
- ⚠️ Bảng này chia nhóm bằng lợi nhuận **sau** ngày chọn. Nó cho biết đoán đúng đáy đáng giá bao nhiêu, không phải cách để đoán.

## Bảng 3. Thêm tín hiệu có tốt hơn không? (giữ 12 tháng, giai đoạn kiểm từ 2024, hơn VN-Index trung bình)

| Tín hiệu lọc thêm | V3 | V3, bỏ GEE | V2 | V2, bỏ GEE | Số mã còn lại mỗi lần (V3) |
|---|---|---|---|---|---|
| Danh sách gốc | −18,9 | −25,5 | −8,2 | −13,7 | 23,5 |
| A: lợi nhuận quý hơn cùng kỳ 2 quý liền | −26,6 | −26,6 | −22,1 | −22,1 | 7,7 |
| B: giá trên trung bình 50 phiên và 3 tháng không giảm quá 5% | −6,1 | −26,0 | −5,2 | −16,6 | 11,3 |
| C: cả A và B | −26,6 | −26,6 | −16,8 | −16,8 | 3,3 |

- Tín hiệu A cũng kém danh sách gốc ở giai đoạn trước 2024 (V3: +12,7 so với +21,5; V2: +19,8 so với +27,8).
- ⚠️ A mới đo nửa lợi nhuận. Phần biên gộp cải thiện chưa đo được vì dữ liệu quý đã lưu không có lợi nhuận gộp.
- Ngưỡng của các tín hiệu lấy nguyên từ bản nháp V4, không chỉnh theo kết quả.

## Các thiên lệch đã biết (Known biases)

- **Chỉ có mã sống sót.** 243 mã là mã còn niêm yết và đủ thanh khoản tháng 7/2026. Kết quả so với VN-Index đẹp hơn thực tế.
- **BCTC là bản đã điều chỉnh lại**, không phải bản nhà đầu tư thấy lúc đó. Phân ngành và sàn là của hiện nay.
- **VN-Index không tính cổ tức**, còn giá cổ phiếu có tính. So sánh thiên vị cho bộ lọc khoảng bằng tỷ suất cổ tức mỗi năm.
- **Chưa trừ phí giao dịch và thuế.**
- **Mẫu rất nhỏ.** Từ 2024 có 6 lần chọn, mỗi lần giữ 12 tháng nên chồng lên nhau. Thực chất chỉ khoảng 2 giai đoạn độc lập.
- **Vài mã kéo cả trung bình.** GEE là ví dụ, nên hãy đọc trung vị cùng với trung bình.
- **Giá gốc quá khứ là giá dựng lại.** 25% lượt chọn của V3 (giữ 12 tháng) dùng giá có độ tin cậy thấp. Bỏ các lượt đó, V3 hơn rổ 11,1 điểm %
  trước 2024 và 1,5 điểm % từ 2024, tức kết luận 1 không đổi.
- **Số cổ phiếu là ước tính** (spec mục 7C), bỏ sót phát hành riêng lẻ và ESOP cho đến báo cáo năm kế tiếp.

## Đã kiểm tra gì

- Đổi toàn bộ giá, BCTC và sự kiện sau ngày chọn thì danh sách tại ngày chọn không đổi (kiểm trên 8 mã thật, một ngày).
- Danh sách "6 cổng" trùng khớp với danh sách chính bộ lọc trả về.
- Dựng lại lần chạy 29/10/2026 với số cổ phiếu ước từ vốn góp: ra đúng 28/28 mã.
- Test chỉ cho thấy code chạy đúng ý trên các dữ liệu này, không chứng minh số liệu gốc đúng.
