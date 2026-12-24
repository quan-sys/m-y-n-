# SPEC: Chấm điểm danh sách bằng kết quả thật

Trạng thái: **ĐÃ DUYỆT 24/12/2026** (chủ dự án chọn "Duyệt, viết code").
Ngày: 24/12/2026. Gốc: `main` (PR #52–#55 đã gộp 24/12). Hướng do chủ dự án chọn 24/12.

## 0. Giải thích ngắn

**Vấn đề.** Kiểm chứng quá khứ dùng dữ liệu đã xem nhiều lần, nên kết quả tốt có thể do may. Cách sạch nhất là ghi danh sách lại **trước**
khi biết kết quả, rồi chờ xem.

**Cách làm.** Mỗi lần chạy máy lọc, máy tự cất hai danh sách vào sổ, sau đó không ai được sửa:
- **Bản chính:** đúng danh sách bộ lọc đang ra, không đổi gì.
- **Bản H1:** giống hệt bản chính, chỉ khác một cổng. M-Score là điểm nghi ngờ doanh nghiệp làm đẹp báo cáo. Bản chính loại mã có điểm trên
  −1,78 (ngưỡng của Mỹ), bản H1 loại 10% mã có điểm cao nhất ngày hôm đó.

Sau 3, 6 và 12 tháng, một lệnh khác đo xem mỗi danh sách lãi hay lỗ bao nhiêu, so với VN-Index và với **rổ thanh khoản** (mua đều tất cả
các mã đủ thanh khoản và định giá được trong ngày đó).

**Ví dụ (số giả định).** Chạy ngày 10/2/2027, bản chính có mã A, bản H1 thay A bằng B. Giá mua giả định là giá đóng cửa 11/2/2027. Đến 11/2/2028,
bản chính lãi 8%, H1 lãi 11%, rổ lãi 9%. Sổ ghi: H1 hơn bản chính 3 điểm %, bản chính kém rổ 1 điểm %.

**Không làm.** Không đổi danh sách chính, không đổi ngưỡng, không đặt lệnh, không tính lãi lỗ tiền thật.

**Phải chờ lâu.** ⚠️ Trong 18 lần chọn quá khứ, hai bản trùng nhau khoảng 20/25 mã, và H1 hơn bản chính trung bình 4 điểm % nhưng dao động 6 điểm %
giữa các lần (`h14_TAT_CA_ma.csv`). Một hai lần đo vì vậy không nói lên điều gì. Xem điều kiện ở mục 1D.

## 1. Scope

### 1A. Ghi sổ, tự động trong `scripts/screen.py`
- Chỉ ghi khi chạy với dữ liệu mới **và** ngày chạy là hôm nay (giờ Việt Nam). Chạy lại lần cũ (`--replay`) hoặc `--as-of` ngày đã qua
  thì không ghi, vì khi đó đã biết kết quả. Màn hình nói rõ có ghi hay không và lý do.
- Mỗi lần ghi gồm ba nhóm: `CHINH`, `H1`, `RO` (rổ thanh khoản: mọi mã có `data_status = OK`).
- H1 dùng đủ 6 cổng như bản chính, chỉ thay cờ M-Score bằng "thứ hạng phần trăm ≥ 90% trong mọi mã có M-Score tại ngày chạy", cùng công thức với
  `src/kiem_chung/adjustments.py`. Mã không tính được M-Score vẫn bị loại như bản chính. Mức 10% nằm trong `config/screen.yaml`
  (`TRACK_H1_WORST_MSCORE_PCT`), không viết cứng trong code.
- ⚠️ Khác với lúc kiểm chứng: quá khứ phải dùng 4 cổng vì thiếu năm dữ liệu. Ở đây dùng 6 cổng để hai bản chỉ khác nhau đúng một điểm.
- Nếu trên 5% mã trong phạm vi bị lỗi tải (`TRACK_MAX_API_ERROR_SHARE`), lần đó vẫn lưu nhưng ghi `KHONG_DU_DU_LIEU` và không được tính.

### 1B. Lần chính thức
- Mỗi quý BCTC chỉ **lần chạy đủ dữ liệu đầu tiên** được tính vào kết luận (theo `expected_latest_quarter`). Các lần khác vẫn được lưu và đo,
  nhưng để riêng. Nhờ vậy không thể chạy nhiều lần rồi chọn lần đẹp.
- Lần chính thức đầu tiên phải từ ngày 30/1/2027 (`TRACK_START`, hạn BCTC Q4/2026) và **sau khi** bản sửa lợi nhuận lõi đã gộp. Chạy trước ngày đó
  vẫn được lưu nhưng không tính.

### 1C. Đo kết quả, lệnh mới `scripts/cham_diem.py`
- Mua giả định ở giá đóng cửa của phiên **đầu tiên sau** ngày chạy. Bán giả định ở phiên cuối cùng không muộn hơn đúng 3, 6, 12 tháng sau.
  Mỗi mã một số tiền bằng nhau. Dùng lại `src/kiem_chung/returns.py`.
- Lệnh tự tìm kỳ nào đã đến hạn mà chưa đo. Đo muộn vài tuần không làm đổi mốc mua và mốc bán.
- Giá mua và giá bán của một mã luôn lấy từ **cùng một lần tải**, vì nguồn sửa lại toàn bộ giá cũ sau mỗi lần chia cổ tức. So giá đã lưu
  với giá tải mới sẽ ra lãi lỗ sai. Giá lưu trong sổ chỉ để đối chiếu.
- Mã ngừng giao dịch giữa chừng: lấy giá cuối cùng và ghi rõ. Mã không có giá: ghi `MISSING_DATA` và đếm, không bỏ im lặng. Danh sách
  thiếu giá trên 10% số mã (`TRACK_MAX_MISSING_SHARE`) thì kỳ đó không được tính.
- Mỗi danh sách ra: lợi nhuận, hơn/kém rổ, hơn/kém VN-Index, lợi nhuận sau khi bỏ mã tăng mạnh nhất. Thêm một dòng H1 trừ bản chính.
- Kết quả đã đo thì không sửa. Đo lại thì ghi vào thư mục ngày mới, và lần đo đầu là lần được tính.

### 1D. Khi nào được kết luận, chốt trước
- **Trước mốc 8 lần chính thức có đủ kết quả 12 tháng** (khoảng 3 năm, cuối 2029 nếu bắt đầu 2/2027): chỉ báo số, không kết luận bản nào hơn,
  không đổi thông số. Khớp với mục FT1 của `docs/SPEC_FORWARD_TEST.md`.
- Tới mốc đó, H1 **đạt** khi hơn bản chính ở trung bình 12 tháng, cả khi tính đủ mã lẫn sau khi bỏ mã tăng mạnh nhất của mỗi bản, **và** thắng ít nhất 60%
  số lần hai bản khác nhau. Đạt thì viết spec đề xuất đổi, vẫn cần duyệt. Không đạt thì ngừng theo dõi H1.
- Kết quả 3 và 6 tháng chỉ để tham khảo.
- ⚠️ 8 lần cách nhau 3 tháng chồng lấn nhau, thực chất chỉ khoảng 3 giai đoạn độc lập. Đạt vẫn có thể do may.

## 2. Data Rules
- Chỉ dùng dữ liệu máy lọc đã tải trong lần chạy và giá KBS khi đo. VN-Index lấy từ KBS `index/VNINDEX/data_day` ✅ (gọi thử được ngày 24/12/2026).
- Không dùng giá gốc dựng lại trong `data/price_history/2026-07-24`, vì sai ở nhiều mã. Lợi nhuận tính từ giá KBS đã điều chỉnh, tải mới khi đo.
- Lỗi tải thì ghi nguyên văn lỗi, không điền số thay thế. Mỗi dòng có `source`, `as_of`, `data_status`.
- Sổ **chỉ thêm, không sửa, không xoá**. Phát hiện sai thì thêm bản đính chính mới có trường `dinh_chinh_cho`.

## 3. Required Output Schema
Lưu trong repo, không nằm ở `runs/` vì thư mục đó không được đưa lên GitHub. Repo đang công khai nên hai danh sách cũng công khai.
- `data/theo_doi/<ngày chạy>[_N]/danh_sach.csv`: `nhom` (`CHINH`/`H1`/`RO`), `thu_hang`, `ticker`, `price_vnd`, `norm_pe`, `cheap_score`, `m_score`,
  `m_score_pct`, `icb3_name`, `quarter`, `source`, `as_of`, `data_status`.
- `data/theo_doi/<ngày chạy>[_N]/thong_tin.json`: quý BCTC, có phải lần chính thức không, mã phiên bản code (git commit), toàn bộ cấu hình lúc chạy, số mã
  lỗi tải, mã băm sha256 của `danh_sach.csv` (để phát hiện nếu bị sửa).
- `data/theo_doi/ket_qua/<ngày đo>/tung_ma.csv`: mỗi mã, mỗi kỳ một dòng: ngày và giá mua, ngày và giá bán, lợi nhuận, `status`.
- `data/theo_doi/ket_qua/<ngày đo>/tong_hop.csv`: mỗi lần chạy, mỗi nhóm, mỗi kỳ một dòng: các số ở mục 1C, số mã có giá, `duoc_tinh`.
- Cập nhật `data_contract.md`, `README.md`, `CHANGELOG.md`.

## 4. Required Local Checks
- `py_compile`, `pytest` xanh. Test không gọi mạng.
- Test bắt buộc: bật ghi sổ thì bản chính không đổi một mã nào; H1 tính tay trên bảng nhỏ; `--replay` và ngày quá khứ không ghi; lần thứ hai
  trong quý không thành chính thức; lần thiếu dữ liệu không được tính; không ghi đè thư mục cũ; sổ bị sửa thì lệnh đo dừng và báo; chưa đến hạn
  thì không đo; mã chia cổ tức ra đúng lợi nhuận; mã mất giá được đếm.
- Chạy thử thật lệnh lấy VN-Index và giá vài mã trước khi coi là xong.

## 5. Thiên lệch đã biết (Known biases)
- Chưa trừ phí và thuế. Như nhau cho các danh sách, nhưng làm chúng đẹp hơn thực tế.
- ⚠️ Giá cổ phiếu đã cộng cổ tức, VN-Index thì không. Vì vậy so với VN-Index có lợi cho danh sách. So với rổ công bằng hơn.
- Mua ở giá đóng cửa là giả định, mã ít giao dịch có thể không mua được đúng giá đó.
- Công thức có thể đổi giữa các lần chạy. H1 và bản chính vẫn so được vì cùng code trong cùng ngày. Kết quả bản chính so rổ phải đọc theo phiên bản.
- Lợi thế so với kiểm chứng quá khứ: mã hủy niêm yết sau ngày ghi vẫn nằm trong sổ, và BCTC là bản đang có tại ngày chạy.

## 6. Must NOT Include
- Không đổi thứ hạng, cổng hay ngưỡng của bản chính. Không theo dõi H2, H3, H4 hay thêm bản thứ ba.
- Không đưa lần chạy 13/12/2026 vào sổ: đã biết giá sau đó, còn lỗi lợi nhuận ảo, và chưa có bản H1.
- Không quản lý danh mục, không tín hiệu mua bán, không bảng điều khiển, không thêm thư viện.

## 7. Ghi chú khi viết code
- Lỗi tải giá khi đo (mạng hỏng, nguồn từ chối) khác với "không có giá": kỳ đó được **hoãn**, chạy lại sau, không ghi thành thiếu dữ liệu.
- Tỷ lệ lỗi tải là số lớn hơn trong hai số: mã không tải được giá trên mọi mã trong phạm vi, và mã thiếu BCTC do lỗi tải trên các mã được định giá.
- Phiên của chính ngày đo không được dùng, vì trong giờ giao dịch đó chưa phải giá đóng cửa.
