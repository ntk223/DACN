# Kết quả luồng end-to-end

- Run: `20261207T061310Z-706ffe7c`
- Driver: **codex**; provider: **Docker thật**
- Kết quả: **PASS — 12/12 kiểm tra đạt**
- Thời gian: 61.17 giây; MCP calls: 14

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

SDK là luồng xác định bằng code; Codex là agent AI gọi MCP thực tế.
Chi tiết: [JSON](report.json), [tool calls](tool-calls.json), [server log](server.log).
