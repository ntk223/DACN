# Phiếu UAT — Sandbox Kit Clone

Trạng thái mẫu: **CHƯA THỰC HIỆN**. Không đánh dấu đạt trước khi người nghiệm thu kiểm tra.

Phạm vi hiện tại là backend/MCP, không có bước thao tác giao diện. Các mục dưới đây
là phiếu nghiệm thu sau kiểm thử tự động, không được tự suy ra PASS từ pytest.
Đối chiếu mã AT/IT/AG tại [danh mục kịch bản](test-scenarios.md).

- Commit / image ID: …
- Run ID / đường dẫn summary: …
- Ngày, người thực hiện, người nghiệm thu: …
- Môi trường: Docker test riêng, một gateway/process/database; dữ liệu thử nghiệm.

| Mã | Bước thực hiện | Kết quả mong đợi | Thực tế/minh chứng | Xác nhận |
| :--- | :--- | :--- | :--- | :--- |
| UAT-01 | Chạy `make verify-agent`; xem prompt/tool log và file sau stop | Agent gọi MCP thật; 55 → sửa → 110; file còn trong VFS | Chưa thực hiện | Chưa xác nhận |
| UAT-02 | Hai phía cùng sửa file, thử sandbox_wins và error | Cảnh báo/ghi đè hoặc giữ bản kho đúng policy | Chưa thực hiện | Chưa xác nhận |
| UAT-03 | Ghi file trong sandbox; tắt đột ngột đúng gateway test; bật lại cùng DB | Nhận đúng sandbox/file, không tự replay lệnh | Chưa thực hiện | Chưa xác nhận |
| UAT-04 | Theo AT-14: thử lệnh bị chặn; xóa 2/5 file rồi pull không token; đổi inventory và thử token cũ; cuối cùng dùng token đúng trong workspace disposable | Lệnh không chạy; VFS giữ nguyên khi chưa có token hợp lệ; chỉ áp dụng đúng snapshot được xác nhận | Chưa thực hiện | Chưa xác nhận |
| UAT-05 | Upload đúng 50 MB theo chunk, đối chiếu hash rồi đọc trong sandbox | Đúng byte/hash; không làm hỏng file cũ; kiểm tra quota riêng | Cần bổ sung kịch bản 50 MB; chưa thực hiện | Chưa xác nhận |
| UAT-06 | TTL với file mới; thử PAUSED; tạo orphan trong Docker test riêng | File về VFS trước cleanup; không dọn PAUSED/STARTING | Chưa thực hiện | Chưa xác nhận |
| UAT-07 | Đối chiếu hành vi chuẩn FakeProvider/Docker theo thiết kế | Từng case có bằng chứng cho cả hai provider | Chưa thực hiện | Chưa xác nhận |

Chỉ chấp nhận khi kịch bản bắt buộc đạt, không còn lỗi gây mất dữ liệu và có người nghiệm thu
xác nhận. Nếu thiếu điều kiện hoặc test chưa triển khai, ghi BLOCKED/CHƯA ĐẠT cùng lý do.
Thao tác kill/xóa chỉ áp dụng đúng gateway và tài nguyên test có run ID đã ghi ở đầu phiếu.
