# Lưu trữ

Thư mục này giữ code của hệ thống định lượng đầy đủ không còn dùng cho việc lọc
(theo dõi chu kỳ ngành hàng tuần, danh mục, backtest walk-forward, forward test, so sánh benchmark,
các script probe/audit một lần, quy trình bàn giao ChatGPT) cùng test của chúng.

- Bản đầy đủ, chạy được nguyên trạng: nhánh `archive/quant-full-2026-12` (commit `1d9a35f`).
  Code trong thư mục này **không chạy trực tiếp** từ đây vì đường dẫn import đã đổi; muốn chạy lại hãy checkout nhánh đó.
- `runs/2026-10-29/`: script, dữ liệu thô và kết quả của lần chạy toàn thị trường 29/10/2026
  (không gồm các file PDF chính thức, vẫn có trong gói bàn giao). Test `tests/test_screen.py` dùng thư mục này
  để chứng minh bộ lọc mới tính lại đúng 28 mã cũ.
- `README_OLD.md`: README trước khi thu gọn.

Tài liệu cũ trong `docs/` và dữ liệu trong `data/` được giữ nguyên vị trí.
