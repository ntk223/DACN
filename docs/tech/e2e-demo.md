# Demo end-to-end: agent → MCP → Docker → VFS

Luồng này kiểm chứng tiêu chí A1: agent tạo workspace, ghi chương trình qua MCP,
chạy thật trong sandbox Docker, nhận kết quả về VFS và đọc lại sau khi sandbox đã bị xóa.
Thêm một lượt sửa mã/chạy lại để kiểm chứng tự đẩy thay đổi trước lệnh kế tiếp.

## Chạy

Yêu cầu: Python và các dependency hiện có của dự án (`mcp`, `httpx`, `docker`,
`grpcio`, `protobuf`, FastAPI/Uvicorn), Docker daemon, image sandbox.
Chế độ AI cần Codex CLI có hỗ trợ các cờ trong `codex exec --help` và tài khoản
đã đăng nhập (`codex login status`). Lần chạy AI sử dụng tài khoản/model mặc định
của CLI và có tiêu thụ lượt sử dụng. Không cần Claude Code hoặc API key riêng.

```bash
make image       # chỉ cần nếu chưa có image sandbox-kit/sandbox:w2
make test-e2e    # client SDK chạy xác định, không sử dụng AI
make demo-e2e    # Codex thực sự tự gọi các tool MCP
```

Không phải mở server trước. Script tự tạo server ở cổng localhost còn trống,
database riêng và thư mục kết quả `.run/e2e/<run-id>/`.
Server được tắt sau lần chạy; database và báo cáo được giữ lại để xem.
Không thay đổi cấu hình Codex dùng chung: cấu hình MCP chỉ truyền cho lần chạy này.

Tùy chọn:

```bash
python3 scripts/demo_e2e.py --driver codex --timeout 300
python3 scripts/demo_e2e.py --driver sdk --output-dir /tmp/skc-e2e-new-run
```

Thư mục `--output-dir` phải chưa tồn tại. Thiếu Docker/image hoặc agent không chạy
được sẽ trả mã thoát khác 0 và báo FAIL; không âm thầm chuyển sang FakeProvider/SDK.

## Kịch bản

| Bước | Thao tác | Kỳ vọng |
| :--- | :--- | :--- |
| 1 | `workspace_create` | Một workspace và session mới |
| 2 | `file_write` tạo `app.py`, `input.json` | Input có số 1–10 và mã riêng của lần chạy |
| 3 | `sandbox_start` | Sandbox Docker có file được xuất từ VFS |
| 4 | `command_run`: `python3 app.py` | Exit code 0; sinh `result.json`, tổng 55 |
| 5 | `sync_pull` → `file_read` | File được nhận vào VFS; tổng 55, count 10, mã lần chạy đúng |
| 6 | `file_edit`: đổi hệ số từ 1 sang 2 | Mã trong VFS được sửa |
| 7 | `command_run` lại | Tự push mã mới; chạy cùng sandbox, tổng 110 |
| 8 | `sync_pull` → `file_read` | VFS nhận file kết quả mới, tổng 110 |
| 9 | `sandbox_stop(force=false)` → `sandbox_status` | STANDBY; container và volume bị dọn |
| 10 | `file_read` sau stop | Kết quả 110 vẫn còn trong VFS |

Runner đối chiếu **12 điều kiện** từ lịch sử tool call, database chỉ đọc,
Docker API và download HTTP độc lập. PASS không dựa vào lời kết luận của agent.
Runner kiểm tra kết quả trước khi thực hiện cleanup dự phòng; cleanup khi test lỗi
không được tính là hệ thống đã stop thành công.

Codex chỉ được cấu hình MCP server test với danh sách tool giới hạn, tắt shell,
apps, hooks, multi-agent và web search; sandbox của CLI ở chế độ read-only.
Các tool test được cấp quyền cho lần chạy để không cần bấm xác nhận từng bước.
Đây là quyền cho môi trường demo riêng, không phải cấu hình để sử dụng với dữ liệu thật.
Tham khảo cấu hình [MCP của Codex](https://learn.chatgpt.com/docs/extend/mcp?surface=cli).

## Đọc kết quả

Cuối lệnh có đường dẫn báo cáo và dòng `PASS: 12/12` hoặc `FAIL`.

| File | Nội dung |
| :--- | :--- |
| `report.md` | Báo cáo ngắn để trình bày |
| `report.json` | Kết quả từng kiểm tra, actual, thời gian, lỗi và image ID |
| `tool-calls.json` | Tool, tham số và kết quả MCP thực tế |
| `server.log` | Log server của riêng lần chạy |
| `agent-events.jsonl` | Sự kiện gốc từ Codex, gồm lời gọi MCP (chỉ chế độ Codex) |
| `agent-final.txt` | Kết luận của agent; không dùng làm tiêu chí PASS |
| `prompt.txt` | Nhiệm vụ đã giao cho agent |
| `failure.log` | Traceback khi có lỗi |

`make test-docker` / `make test` có một regression test chạy toàn luồng SDK qua
HTTP và Docker thật. AI chạy riêng bằng `make demo-e2e`, tránh phụ thuộc tài khoản
và độ trễ model trong pytest. Một luồng E2E với 12 kiểm tra không tương đương
12 test case pytest, cũng không chứng minh toàn bộ các nhánh W4 đã được agent test.

Không quét orphan toàn daemon trong demo; cleanup chỉ xử lý session thuộc database
riêng của lần chạy. TTL 600 giây giới hạn thời gian sống của sandbox demo.
