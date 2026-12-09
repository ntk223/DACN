# Chạy thử MCP trực tiếp — 07/12/2026

- Kết quả: **PASS — 12/12 điều kiện đạt**
- Agent: Codex; MCP: `sandbox-kit` → `http://127.0.0.1:8000/mcp/`
- Docker thật; 14 lời gọi MCP; 103.74 giây
- Server tiếp tục chạy tại http://127.0.0.1:8000/admin/

| Kiểm tra | Kết quả |
| :--- | :--- |
| Tạo đúng một workspace qua MCP | PASS |
| Các tool trả kết quả thành công | PASS |
| Đủ các thao tác MCP trên cùng phiên | PASS |
| Kết quả được sinh trong sandbox | PASS |
| Hai lần thực thi Docker thành công | PASS |
| Lần đầu pull/đọc kết quả tổng 55 | PASS |
| Sửa qua VFS, tự push, chạy lại ra 110 | PASS |
| Hai lần nhận result.json về VFS | PASS |
| Agent đọc được file sau khi stop | PASS |
| Database về STANDBY, bỏ sandbox_id | PASS |
| Container và volume đã được dọn | PASS |
| Kiểm chứng độc lập: file VFS còn nguyên | PASS |

[Tool calls](tool-calls.json) · [Kết quả JSON](report.json) · [Sự kiện agent](agent-events.jsonl)


## Minh chứng giao diện

Lượt đầu, chương trình chạy trong Docker và file được pull về VFS: tổng **55**.

![Kết quả lần đầu](01-ket-qua-dau-55.jpg)

Sau khi sửa mã, chạy lại, pull và stop: file vẫn còn trong VFS với tổng **110**.
Trạng thái STANDBY và việc xóa container/volume được kiểm tra riêng trong report.json.

![Kết quả sau stop](02-ket-qua-cuoi-110-sau-stop.jpg)

MCP đã đăng ký trong Codex với tên `sandbox-kit`, URL `http://127.0.0.1:8000/mcp/`.
Ảnh chụp nguyên bản từ giao diện; log và JSON là dữ liệu thực của lần chạy này.
