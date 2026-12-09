# Ma trận kiểm chứng pipeline v1

| Tiêu chí | Kiểm tra tự động hiện có | Giới hạn/chưa đủ để nghiệm thu |
| :--- | :--- | :--- |
| A1: ứng dụng chạy qua MCP và kết quả về VFS | Integration E2E SDK; workload Express/Python; job agent riêng | Chạy job agent mới có bằng chứng agent thật |
| A2: xung đột đồng bộ | test_sync_push, test_gateway_e2e; push Docker | Chưa ánh xạ từng case chuẩn thiết kế thành UAT riêng |
| A3: phục hồi sau sự cố | lifecycle recovery; SIGKILL Manager thật trên Docker | Không phải kiểm thử mất host hoặc mất volume; cần demo restart HTTP server theo UAT |
| A4: chặn lệnh và mass-delete | command_policy; token REST/MCP; boundary tests; UI build | UAT cần quan sát thao tác xác nhận/hủy trên UI |
| A5: upload file 50 MB | HTTP upload roundtrip và blob/quota đã có | Test upload nhỏ hơn và blob 33 MiB không thay thế tiêu chí 50 MB; chưa nghiệm thu A5 |
| A6: TTL/orphan | FakeProvider bao phủ chính sách/biên; Docker lifecycle/manual orphan | Chưa chứng minh mọi nhánh scheduler theo tuổi trên Docker |
| A7: hành vi chuẩn trên hai provider | core FakeProvider + integration Docker | Hai nhóm không có số case trùng hoàn toàn; chưa tuyên bố ma trận 9 case chuẩn đã hoàn tất |
| Workload Express | 22 test HTTP, CRUD và input lỗi | Ứng dụng mẫu, không phải test nền tảng bổ sung |
| Workload Python | 88 case/HTTP, nghiệp vụ, concurrency, restart API | Không phải benchmark, không chứng minh khôi phục toàn host |
| Tính đúng pipeline | Test skip/empty/missing/duplicate JUnit, false PASS, command failure và workflow artifact | Vẫn cần chạy workflow trên GitHub để kiểm chứng môi trường hosted |

Danh sách tên test bắt buộc là [required-tests.json](required-tests.json).
Đổi tên/xóa một test quan trọng phải cập nhật ánh xạ có chủ đích; bộ tổng hợp sẽ báo lỗi
nếu tên đó không có trong JUnit. Các kịch bản UAT còn thiếu là đầu việc tiếp theo,
không được ẩn dưới một pipeline xanh.
