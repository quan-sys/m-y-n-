# Đọc báo cáo, kiểm tra chuyển sàn và đối chiếu cổ tức

Phạm vi được chủ dự án duyệt ngày 01/01/2027, theo đề xuất sửa nguồn 31/12/2026 và yêu cầu kiểm tra cổ tức. PR #58 đã lưu lần tham khảo 24/12/2026. Việc triển khai diễn ra trên nhánh riêng.

## Scope

1. Đọc cùng một khoản lãi vay dù Vietcap đổi tiêu đề. Kiểm tra trực tiếp trên các mẫu có dữ liệu trước khi ghi sổ.
2. Kiểm tra đúng nhóm chuyển sàn sau ngày 28/12/2026, giữ phép kiểm tra cũ cho dữ liệu trước mốc này.
3. Đối chiếu lợi suất KBS và CafeF. Chỉ xử lý khoản cổ tức tiền mặt đã có thông báo của VSDC và giá tại sự kiện khớp. Cảnh báo để kiểm tra thủ công nếu còn bất đồng.

## Data Rules

- Báo cáo kết quả kinh doanh phi tài chính, năm và quý. Chỉ nhận hai tên của isa8 đã đối chiếu. Giữ nguyên tên gốc, dấu, đơn vị và kỳ. Đọc tương thích bộ đệm cũ. Giữ nguyên số thiếu và số 0 thật. Báo lỗi khi giá trị mâu thuẫn.
- Dùng danh sách 299 cổ phiếu HNX chốt ngày 24/12/2026 trong bộ dữ liệu bàn giao. Từ ngày chuyển sàn, từng mã phải có đúng một dòng cổ phiếu trên HOSE. Không áp ngược vào lịch sử, không giả lập giá ngày dừng giao dịch.
- Đơn vị giá là nghìn đồng, cổ tức là đồng. Dùng hai đầu kỳ từ cùng lần tải. So sánh tỷ lệ để loại trừ điều chỉnh phát sinh sau kỳ nắm giữ. Chỉ xét quyền khi ngày mua trước ngày giao dịch không hưởng quyền và ngày bán từ ngày đó trở đi. Kiểm tra hệ số (giá trước quyền trừ cổ tức) chia giá trước quyền. Không cộng thêm lần nữa khi giá đã điều chỉnh. Các trường hợp đã xác minh là [SIP](https://vsdc.vn/vi/ad1/202240) và [TV2](https://vsdc.vn/vi/ad1/203052).

## Required Output Schema

Giữ cấu trúc dữ liệu cũ. Tên nội bộ là interest_expenses. Kết quả chấm điểm ghi nguồn điều chỉnh khi áp dụng. Đối chiếu riêng nêu mã, khoảng đo, nguồn, ngày kiểm tra, trạng thái, lý do và lợi suất hai bên.

## Required Local Checks

Kiểm tra thật Vietcap, KBS và CafeF ngoài pytest. So sánh PNJ, PVT, VNM, VTO và TIG với bộ đệm 24/12, đối chiếu 40 số lãi vay và lợi nhuận lõi, EBIT từng năm. Chạy lại danh sách tham khảo với LIQUID, so khớp từng byte. Thử trùng, thiếu, sai tên, số 0, chuyển sàn, đơn vị cổ tức, ngày quyền, nguồn đã sửa và sai lệch chưa có căn cứ. Chạy py_compile và pytest.

## Must NOT Include

Không đổi công thức chọn mã, ngưỡng, lịch và luật đánh giá V3/H1, thư viện, tệp lịch sử hay quyết định đầu tư. Không ghi đè dữ liệu gốc. Không suy đoán khi thiếu căn cứ.

## Chạy kiểm tra

```bash
python scripts/smoke_direct_sources.py
python scripts/doi_chieu_co_tuc.py SIP TV2 --tu 2026-07-01 --den 2026-12-31
```

Lệnh thứ hai kiểm tra độc lập, không ghi kết quả vào sổ. Nếu chỉ có giá KBS đã tải, thêm `--kbs-dir THU_MUC`, mỗi mã một tệp `p_MA.csv` với `time,close` từ cùng lần tải cho cả kỳ và có giá hai phiên quanh ngày quyền. CafeF vẫn được truy vấn trực tiếp. Phải chọn đúng ngày có giao dịch. `REVIEW` nghĩa là còn chênh lệch chưa giải thích được và không có lợi suất đã xác nhận. Không dùng kết quả đó để thay giá tự động.

Khi chấm điểm, chỉ sử dụng các cặp giá đã đối chiếu ở ngày quyền trong `src/theo_doi/dividends.py`. Ví dụ SIP có giá trước quyền 49.500 đồng, cổ tức 4.500 đồng, giá tham chiếu sau quyền 45.000 đồng. Nếu KBS còn nguyên cặp giá chưa điều chỉnh, nhân giá mua với 45.000/49.500. Nếu KBS đã điều chỉnh, giữ nguyên. Nếu cặp giá không đủ căn cứ, hoãn kỳ đo và báo mã. Chỉ so sánh trong khoảng nắm giữ. Không tự suy ra sự kiện mới từ mức giảm giá.

Với nhóm chuyển sàn, tệp `config/hnx_2026-12-24.txt` lấy từ cột symbol của các dòng stock trên HNX trong danh sách KBS ngày 24/12. Khi phát sinh hủy niêm yết, thay đổi mã hoặc đổi sàn khác, cần xác minh thông báo, thời điểm có hiệu lực và lập ngoại lệ có ngày trước khi tiếp tục. Không xóa mã khỏi danh sách đối chứng cũ.
