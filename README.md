# Bộ lọc cổ phiếu nghiên cứu (HOSE/HNX)

Công cụ này lọc ra **danh sách mã đáng nghiên cứu**: mã đủ thanh khoản, qua 6 cổng chất lượng BCTC,
và rẻ theo E/P hoặc EBIT/TEV. Mỗi mã có kèm **cờ đỏ**, là những điểm số liệu cần kiểm tra trước khi đọc doanh nghiệp.
Danh sách là điểm bắt đầu nghiên cứu, **không phải khuyến nghị mua**.

Thiết kế: [`docs/SPEC_SCREENER_V2_LEAN.md`](docs/SPEC_SCREENER_V2_LEAN.md).
Hệ thống định lượng đầy đủ cũ (theo dõi ngành, danh mục, backtest) vẫn nguyên vẹn ở nhánh
`archive/quant-full-2026-12` và trong thư mục `archive/` (xem [`archive/README.md`](archive/README.md)).

## Nguồn dữ liệu

Dữ liệu công khai trên web của Vietcap (BCTC, ngành ICB) và KBS (danh sách mã, giá ngày, số cổ phiếu).
Không cần vnstock hay khoá API. Đây không phải API mở chính thức nên có thể đổi bất kỳ lúc nào;
kiểm tra nhanh bằng `python scripts/smoke_direct_sources.py`.

## Cài đặt

```bash
python -m venv .venv
.venv\Scripts\activate          # Windows
pip install -r requirements.txt   # vnstock trong file này không còn cần cho bộ lọc
```

## Chạy

```bash
python scripts/screen.py
```

Lần đầu mất vài giờ vì phải tải giá và BCTC của khoảng 600 mã với nhịp 6 giây/lần gọi (giới hạn của nguồn miễn phí).
Các lần sau nhanh hơn nhiều: BCTC chỉ được tải lại khi đến hạn công bố quý mới hoặc bản lưu cũ hơn 30 ngày.
Nếu nguồn báo quá giới hạn, chương trình dừng lại; chạy lại sau sẽ tiếp tục từ phần đã tải.

Kết quả nằm trong `runs/<ngày>/`:

| File | Nội dung |
|---|---|
| `tom_tat.csv` | **Mở file này bằng Excel.** Mỗi mã một dòng: giá, P/E, EBIT/TEV, F-Score, thanh khoản, cờ đỏ, mới vào hay giữ so với lần trước |
| `rot_ra.csv` | Mã có ở lần trước nhưng lần này rớt, kèm lý do |
| `chi_tiet.csv` | Toàn bộ cột kỹ thuật của danh sách |
| `dinh_gia_tat_ca.csv` | Định giá và cờ đỏ của mọi mã đã định giá, kể cả mã không lọt |
| `coverage.csv` | Mọi mã niêm yết, mỗi mã một lý do bị loại hoặc `SELECTED` |
| `annual_gates.csv`, `restatements.csv`, `fetch_log.csv`, `run_summary.json` | Bằng chứng kiểm tra |

Tính lại lần chạy 29/10/2026 mà không cần mạng (kết quả phải ra đúng 28 mã cũ):

```bash
python scripts/screen.py --replay archive/runs/2026-10-29 --as-of 2026-10-29
```

## Chấm điểm bằng kết quả thật

Mỗi lần chạy thật trong ngày, bộ lọc tự ghi danh sách chính và danh sách thử H1 vào `data/theo_doi/<ngày>/`. Không sửa các file này;
đưa thư mục đó lên GitHub sau khi chạy. Sau 3, 6 và 12 tháng, chạy:

```bash
python scripts/cham_diem.py
```

Lệnh tự tìm kỳ đã đến hạn, tải giá và ghi kết quả vào `data/theo_doi/ket_qua/<ngày đo>/tong_hop.csv`. Mất khoảng 15 phút cho 150 mã.
Cách tính và điều kiện kết luận: `docs/SPEC_CHAM_DIEM_THAT.md`.

## Các bước lọc

1. Lấy danh sách mã; loại UPCoM, ngân hàng/bảo hiểm/chứng khoán và mã bạn tự loại (`EXCLUDED_BY_USER`).
2. Thanh khoản: **trung vị** giá trị giao dịch 20 phiên ≥ 3 tỷ đồng và ≥ 15 phiên có giao dịch.
3. 6 cổng chất lượng trên BCTC năm (STA, SNOA, M-Score, rủi ro phá sản, F-Score, Franchise).
4. E/P và EBIT/TEV theo 4 quý gần nhất; lấy 30% rẻ nhất, tối đa 20 mã mỗi chỉ số (công thức không đổi so với trước).
5. Gắn cờ đỏ (chỉ cảnh báo, không loại mã).

Mọi ngưỡng của bộ lọc nằm ở `config/screen.yaml`; tham số công thức model nằm ở `config/screener.yaml`.
Sửa số liệu đã xác minh bằng tay (ngày công bố BCTC, số cổ phiếu, số từ PDF chính thức) đặt trong `manual_inputs/screen/`.

## Kiểm tra

```bash
pytest
```
