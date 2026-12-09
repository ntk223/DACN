# Nhật ký tool MCP — chạy chương trình trong sandbox

**Lần chạy:** 09/12/2026 · `5d0d7f3d` · **Kết quả: PASS**

- Workspace: `c1c3208e03be`
- Session: `230c8eda73c549729a7b62a0a483ac3b`
- Sandbox: `skc-683628c007`
- MCP: `http://127.0.0.1:8000/mcp/` (Streamable HTTP).
- Tổng: **8 lời gọi, 7 tool khác nhau, 8 thành công**.
- Log trích từ dữ liệu gốc của lần chạy; không chạy lại chương trình.
- Lần chạy gốc không lưu thời điểm riêng cho từng lời gọi; log giữ đúng thứ tự gọi.

| Thứ tự | Tool | Thao tác và kết quả |
| :--- | :--- | :--- |
| 1 | `workspace_create` | Tạo workspace và phiên làm việc. |
| 2 | `file_write` | Ghi main.py vào VFS (chương trình tìm số nguyên tố 1–100). |
| 3 | `sandbox_start` | Bật sandbox Docker, TTL 600 giây; xuất main.py vào /workspace. |
| 4 | `command_run` | Chạy python3 main.py; exit_code=0; 52 ms; 25 số nguyên tố, tổng 1060. |
| 5 | `sync_pull` | Nhận result.json được sinh trong sandbox về VFS. |
| 6 | `file_read` | Đọc result.json từ VFS và đối chiếu danh sách, số lượng, tổng. |
| 7 | `sandbox_stop` | Dừng với force=false; nhận file trước khi xóa sandbox; trạng thái STANDBY. |
| 8 | `file_read` | Đọc lại result.json sau stop; nội dung vẫn còn nguyên. |

## Tham số và kết quả đầy đủ

[JSON có thông tin phiên](tool-calls.json) · [JSONL: mỗi dòng một lời gọi](tool-calls.jsonl)

Mỗi bản ghi có `sequence`, `tool`, `arguments`, `result`, `status`.
Log bao gồm nội dung main.py, stdout/stderr, exit code, thông tin đồng bộ và nội dung file đọc lại.
Kiểm tra Docker API và HTTP health là bước xác minh bên ngoài MCP, không tính vào 8 lời gọi trên.
