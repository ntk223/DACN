# Phiếu UAT — Sandbox Kit Clone

Trạng thái mẫu: **CHƯA THỰC HIỆN**. Không đánh dấu đạt trước khi người nghiệm thu kiểm tra.

Phạm vi hiện tại ưu tiên backend/MCP. Các thao tác xác nhận/hủy trên giao diện trong
UAT-04 được hoãn; trước mắt kiểm chứng token và bảo toàn dữ liệu qua MCP/API.

- Commit / image ID: …
- Run ID / đường dẫn summary: …
- Ngày, người thực hiện, người nghiệm thu: …
- Môi trường: Docker test riêng, một gateway/process/database; dữ liệu thử nghiệm.

| Mã | Bước thực hiện | Kết quả mong đợi | Thực tế/minh chứng | Xác nhận |
| :--- | :--- | :--- | :--- | :--- |
| UAT-01 | Chạy `make verify-agent`; xem prompt/tool log và file sau stop | Agent gọi MCP thật; 55 → sửa → 110; file còn trong VFS | Chưa thực hiện | Chưa xác nhận |
| UAT-02 | Hai phía cùng sửa file, thử sandbox_wins và error | Cảnh báo/ghi đè hoặc giữ bản kho đúng policy | Chưa thực hiện | Chưa xác nhận |
| UAT-03 | Ghi file trong sandbox; tắt đột ngột đúng gateway test; bật lại cùng DB | Nhận đúng sandbox/file, không tự replay lệnh | Chưa thực hiện | Chưa xác nhận |
| UAT-04 | Thử lệnh bị chặn; xóa 2/5 file rồi pull; thử Hủy/xác nhận | Lệnh không chạy; Hủy giữ file; chỉ xóa khi token hợp lệ | Chưa thực hiện | Chưa xác nhận |
| UAT-05 | Upload 50 MB theo chunk, đối chiếu hash rồi đọc trong sandbox | Đúng byte/hash; không vượt quota hoặc làm hỏng file cũ | Chưa thực hiện | Chưa xác nhận |
| UAT-06 | TTL với file mới; thử PAUSED; tạo orphan trong Docker test riêng | File về VFS trước cleanup; không dọn PAUSED/STARTING | Chưa thực hiện | Chưa xác nhận |
| UAT-07 | Đối chiếu hành vi chuẩn FakeProvider/Docker theo thiết kế | Từng case có bằng chứng cho cả hai provider | Chưa thực hiện | Chưa xác nhận |

Chỉ chấp nhận khi kịch bản bắt buộc đạt, không còn lỗi gây mất dữ liệu và có người nghiệm thu
xác nhận. Nếu thiếu điều kiện hoặc test chưa triển khai, ghi BLOCKED/CHƯA ĐẠT cùng lý do.
Thao tác kill/xóa chỉ áp dụng đúng gateway và tài nguyên test có run ID đã ghi ở đầu phiếu.
