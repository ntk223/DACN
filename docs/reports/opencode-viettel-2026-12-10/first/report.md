# Agent E2E — AG-01

- Status: **FAIL**
- Driver: **opencode**; provider: Docker
- Verifier: **4/5** điều kiện
- MCP calls: 15
- Run: `20261210T015405Z-f0c09ee2`

| Điều kiện | Kết quả |
| :--- | :--- |
| Tạo đúng một workspace qua MCP | PASS |
| Các tool trả kết quả thành công | PASS |
| Đủ các thao tác MCP trên cùng phiên | PASS |
| Kết quả được sinh trong sandbox | PASS |
| Hai lần thực thi Docker thành công | FAIL |

Lỗi: Verification: JSONDecodeError: Expecting value: line 1 column 1 (char 0)

Chi tiết: report.json, tool-calls.json, mcp-audit.jsonl, server.log.
SDK relay smoke chỉ kiểm tra hạ tầng; không được tính là AI agent PASS.
