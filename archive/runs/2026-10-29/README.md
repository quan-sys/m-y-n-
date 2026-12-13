# Shortlist toàn thị trường — 29/10/2026

Mở `full_market_2026-10-29/SHORTLIST_REPORT_2026-10-29.md` để đọc kết quả.
`main_analysis_shortlist.csv` là nhóm ưu tiên có quý 3; `shortlist.csv` là kết quả mô hình trước lớp ưu tiên nghiên cứu; `shortlist_watchlist.csv` có lý do cần chờ/đọc thuyết minh.
`coverage_all_market.csv` đối soát tất cả cổ phiếu đã quét, không hàm ý tất cả đều có đủ dữ liệu để tính mọi cổng.

Đầu vào thô thật và nguồn nằm trong `raw/` cùng `current_input_manifest.json`; không chứa khóa đăng nhập hay môi trường Python.
Mã mô hình tham chiếu được chép nguyên từ commit ghi trong environment_manifest, có cấu hình, override dấu lãi vay và lịch sử năm/quý cần thiết; đây không phải bản git đầy đủ.

Tái tính ngoại tuyến sau khi giải nén, với Python/pandas theo environment_manifest:

    python full_market_2026-10-29/compute_annual_gates.py
    python full_market_2026-10-29/audit_share_counts.py
    python full_market_2026-10-29/build_current_shortlist.py
    python full_market_2026-10-29/finalize_outputs.py
    python full_market_2026-10-29/check_run.py
    python full_market_2026-10-29/write_report.py

Không chạy fetch_current_inputs.py để tái tính từ dữ liệu đã lưu; chương trình đó dành cho truy xuất mạng, với giới hạn thư viện gốc được giữ nguyên.
Mọi tệp trong gói (trừ chính bảng băm) có SHA-256 trong FILE_HASHES.json.
