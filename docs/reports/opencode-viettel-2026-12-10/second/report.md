# Agent E2E — AG-01

- Status: **PASS**
- Driver: **opencode**; provider: Docker
- Verifier: **12/12** điều kiện
- MCP calls: 14
- Run: `20261210T015612Z-f1cce575`

| Điều kiện | Kết quả |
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

Chi tiết: report.json, tool-calls.json, mcp-audit.jsonl, server.log.
SDK relay smoke chỉ kiểm tra hạ tầng; không được tính là AI agent PASS.
