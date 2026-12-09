> **Báo cáo chính đã chia theo 8 kịch bản:** [Mở báo cáo theo kịch bản](BAO-CAO-THEO-KICH-BAN.md). Mỗi kịch bản có mục tiêu, cách thực hiện, kết quả mong đợi, kết quả thực tế, kết luận và minh chứng.

# Minh chứng chạy hệ thống và kiểm thử tuần 4

Ngày chụp: **03/12/2026**, giờ Việt Nam. **11 ảnh JPG chụp trực tiếp từ trình duyệt**; ảnh 01–10 là giao diện ứng dụng thật, ảnh 11 là log pytest gốc. Không sửa nội dung hoặc số liệu trong ảnh. Ảnh 09 và 11 cắt vùng để dễ đọc.

## Kết quả mới nhất

| Nội dung | Kết quả |
| :--- | :--- |
| Toàn bộ pytest | **220/220 passed** |
| Failed / errors / skipped | **0 / 0 / 0** |
| Thời gian | **42.78 giây** |
| Nhóm liên quan W4 | **62/62**, là tập con của 220 |
| Docker thật | **8/8**, nằm trong tổng 220 |
| Cảnh báo | 3 cảnh báo deprecation từ thư viện/test |
| Số ảnh | 11 ảnh cho 7 nhóm minh chứng |

Đợt HTTP/MCP lúc 19:50 trước đó đạt 11/11 kịch bản; file gốc được kèm trong `http-mcp-live-results.json`. Đợt chụp ảnh này tái hiện riêng phục hồi, xóa hàng loạt và TTL; dữ liệu trong `screenshot-scenarios.json`. Không cộng số ảnh hoặc số kịch bản HTTP vào tổng test pytest.

## Các nhóm ảnh minh chứng

| Kịch bản | Kết quả quan sát | Ảnh |
| :--- | :--- | :--- |
| Hệ thống hoạt động | Gateway hoạt động, có sandbox RUNNING | 01 |
| Phục hồi sau kill -9 | Cùng sandbox ID, file và gia hạn còn nguyên | 02–03 |
| Nhận file về kho | Nhận 1 file, nội dung 5 file khớp | 04 |
| Chặn xóa hàng loạt và Hủy | Xóa 2/5 cần xác nhận; Hủy giữ 5 file VFS | 05–06 |
| Kiểm tra lệnh nguy hiểm | rm -rf / bị chặn bởi rm-root, enforce | 07 |
| PAUSED và dọn TTL | Quá hạn vẫn giữ PAUSED; resume → STANDBY; file được lưu | 08–10 |
| Hồi quy toàn bộ dự án | 220 passed, không fail/error/skip | 11 |

## Những điểm cần nói rõ với giảng viên

- Phục hồi thử với tiến trình server bị kill và Docker container/volume vẫn còn; không phải thử mất toàn bộ máy chủ hoặc ổ đĩa.
- Bộ ảnh mới dùng **2/5 file**, đợt HTTP trước dùng **4/11 file**; đây là hai bộ dữ liệu demo khác nhau, đều vượt ngưỡng 30%.
- `sync_pull failed` trong sổ thao tác là kết quả mong đợi khi bị chặn xóa hàng loạt, không phải test thất bại.
- Ảnh 07 là kiểm tra chính sách không thực thi lệnh. Nhánh thực sự từ chối thực thi có test enforce và HTTP trả `command_blocked`.
- Auto-orphan tắt ở server demo để giữ container thuộc database khác. Kiểm tra tuổi/STARTING có test tự động; dọn orphan Docker qua REST đạt ở đợt HTTP trước. Các container stopped cũ nếu thấy trong UI không thuộc dữ liệu cần xóa của đợt này.
- Chu kỳ bảo trì demo **1 giây**, mặc định 30 giây. Kịch bản TTL dùng 10 giây, chờ hơn 11 giây trước ảnh PAUSED quá hạn.
- Hệ thống vẫn chạy ở http://127.0.0.1:8000/admin/ sau khi chụp. Thời gian sống sandbox demo có hạn; ảnh là trạng thái tại thời điểm chụp.

## Chú thích ảnh để đưa vào báo cáo

### Hình 01. Hệ thống đang chạy

Trang tổng quan hiển thị gateway hoạt động và một sandbox RUNNING. Ảnh đầu đợt có 3 workspace; kịch bản TTL tạo thêm một workspace riêng.

![Hình 01. Hệ thống đang chạy](01-he-thong-dang-chay.jpg)

### Hình 02. Trước khi tắt đột ngột server

Sandbox skc-9e917f2085 có recovery-evidence.txt chứa MINH CHUNG PHUC HOI W4. File chưa được nhận về VFS trước khi kill server.

![Hình 02. Trước khi tắt đột ngột server](02-truoc-phuc-hoi-file-trong-sandbox.jpg)

### Hình 03. Sau khi phục hồi server

Kill -9 PID 19365, khởi động lại thành PID 31967. Cùng sandbox skc-9e917f2085 vẫn đọc được file cũ. API xác nhận ID và thời hạn không thay đổi.

![Hình 03. Sau khi phục hồi server](03-sau-phuc-hoi-cung-sandbox-file-con-nguyen.jpg)

### Hình 04. Nhận file về VFS thành công

Nhận về kho: 1 file, 23 B; so sánh nội dung trả KHỚP với 5 file. Sau pull, revision kho 5 có thể khác watermark sandbox 4; kết quả KHỚP dựa trên SHA nội dung.

![Hình 04. Nhận file về VFS thành công](04-pull-thanh-cong-noi-dung-khop.jpg)

### Hình 05. Chặn xóa hàng loạt

Xóa demo-0.txt và demo-1.txt trong sandbox rồi nhận về kho. 2/5 file = 40%, vượt 30%; UI liệt kê hai file và yêu cầu xác nhận trước khi xóa khỏi VFS.

![Hình 05. Chặn xóa hàng loạt](05-chan-xoa-hang-loat-2-tren-5-file.jpg)

### Hình 06. Hủy xác nhận: VFS giữ nguyên

Bấm Hủy: VFS vẫn có đủ 5 file, bao gồm hai file đang định xóa. Nội dung recovery-evidence.txt không đổi. Sau ảnh, hai file sandbox được khôi phục từ VFS.

![Hình 06. Hủy xác nhận: VFS giữ nguyên](06-huy-xoa-vfs-van-du-5-file.jpg)

### Hình 07. Bộ chặn lệnh nguy hiểm

Tab Kiểm tra lệnh đánh giá rm -rf / là BỊ CHẶN bởi rm-root, lớp 1=enforce. Tab này không thực thi lệnh; nhánh chặn thực thi được kiểm chứng bằng test tự động và HTTP riêng.

![Hình 07. Bộ chặn lệnh nguy hiểm](07-bo-chan-lenh-enforce.jpg)

### Hình 08. PAUSED được bảo vệ dù quá TTL

Workspace cefe01306b14, sandbox skc-0b984db1e3: TTL 10 giây, chờ hơn 11 giây. UI đồng thời hiển thị Tạm dừng, thực tế paused và đã quá hạn; container vẫn còn.

![Hình 08. PAUSED được bảo vệ dù quá TTL](08-paused-van-ton-tai-du-da-qua-ttl.jpg)

### Hình 09. Sau resume: runner dọn sandbox hết hạn

Cùng workspace cefe01306b14 về Chờ bật (STANDBY), sandbox ID thành dấu —. API và Docker xác nhận container/volume đã bị dọn. Ảnh cắt vùng để tập trung vào dòng phiên liên quan.

![Hình 09. Sau resume: runner dọn sandbox hết hạn](09-sau-ttl-phien-ve-standby.jpg)

### Hình 10. File vẫn còn sau khi dọn TTL

VFS của workspace cefe01306b14 giữ ttl-evidence.txt với nội dung DU LIEU DUOC GIU TRUOC KHI DON TTL. File đã được nhận về trước khi container/volume bị xóa.

![Hình 10. File vẫn còn sau khi dọn TTL](10-file-ttl-duoc-giu-trong-vfs.jpg)

### Hình 11. Kết quả pytest nguyên bản

Log mới ghi 220 passed, 3 warnings in 42.78s. JUnit xác nhận 0 failures, 0 errors, 0 skipped. Ảnh trình duyệt hiển thị log gốc, không phải Terminal giả lập.

![Hình 11. Kết quả pytest nguyên bản](11-ket-qua-220-test-pass.jpg)

## Bằng chứng gốc đi kèm

- `pytest-output.txt`, `pytest.xml`, `pytest-summary.json`: log, từng test case và số liệu lần chạy mới.
- `screenshot-scenarios.json`: PID, sandbox ID, VFS và trạng thái TTL đợt chụp ảnh.
- `http-mcp-live-results.json`: kết quả 11 kịch bản HTTP/MCP đã kiểm chứng ở đợt trước.
- `image-manifest.json`: kích thước, thời gian lưu và SHA-256 từng ảnh gốc.

## Đoạn trình bày ngắn

> Em đã chạy hệ thống bằng Docker thật và chụp các tình huống của tuần 4. Khi kill server rồi khởi động lại, sandbox ID không đổi và file chưa nhận về vẫn còn. Xóa 2/5 file trong sandbox bị chặn vì vượt 30%; hủy xác nhận thì kho vẫn giữ đủ 5 file. Sandbox tạm dừng vẫn được giữ dù quá hạn; sau resume, hệ thống nhận file về trước khi dọn container và volume. Lần chạy lại toàn bộ bộ kiểm thử đạt 220/220, không có test bỏ qua, gồm 8 test Docker thật.
