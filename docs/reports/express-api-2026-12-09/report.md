# Báo cáo chạy API Express trong sandbox

**Ngày:** 09/12/2026. **Kết quả: 22/22 test HTTP đạt**, 0 fail, 0 skip.

## Đã xây dựng

- API quản lý công việc bằng Express: health, danh sách, tạo, đọc, cập nhật hoàn thành và xóa.
- Kiểm tra dữ liệu đầu vào, JSON lỗi, giới hạn body 16 KiB, lỗi ID và 404.
- Bộ test Node gửi HTTP thật tới API đang lắng nghe localhost trong container; không mock request.
- Runner MCP tự ghi mã, cài Node/dependency, chạy test, pull báo cáo và dừng sandbox.
- Dữ liệu công việc là in-memory, không lưu qua lần restart API. Kết quả kiểm thử được lưu bền trong VFS.

## Môi trường và minh chứng

- Workspace: `8ef83cb88eef`; session: `54be7a9fe32c4410b77869d126f23bd4`.
- Sandbox: `skc-af441af192`; hostname: `a492a5b287f7`.
- Node: `v22.23.5`; Express: `5.3.0`; cwd: `/workspace`; Docker marker: `true`.
- Node tải từ nodejs.org, kiểm tra SHA-256; dependency cài bằng `npm ci --ignore-scripts` với lockfile.
- API chỉ lắng nghe trong container; không mở cổng API ra host.
- Test runner: 290,83 ms, exit code 0. Thời gian này không gồm cài Node/dependency.
- 17 lời gọi MCP được ghi tham số, kết quả, thời gian bắt đầu và thời lượng từng lần gọi.
- Đã pull test-results.json về VFS và đối chiếu nội dung sau stop; node_modules không được lưu vào VFS.

## Kịch bản kiểm thử

| STT | Kịch bản | Kết quả |
| :--- | :--- | :--- |
| 1 | GET /health returns 200 and service identity | PASS |
| 2 | GET /api/todos initially empty | PASS |
| 3 | POST valid todo returns 201, trims title and sets Location | PASS |
| 4 | GET created todo returns stored data | PASS |
| 5 | POST missing title returns 400 | PASS |
| 6 | POST whitespace title returns 400 | PASS |
| 7 | POST numeric title returns 400 | PASS |
| 8 | POST title over 120 characters returns 400 | PASS |
| 9 | POST unsupported fields returns 400 | PASS |
| 10 | PATCH completed=true returns updated todo | PASS |
| 11 | PATCH wrong completed type returns 400 | PASS |
| 12 | PATCH extra fields returns 400 | PASS |
| 13 | GET list preserves update and rejects invalid writes | PASS |
| 14 | GET unknown todo returns 404 | PASS |
| 15 | GET non-numeric id returns 400 | PASS |
| 16 | POST malformed JSON returns JSON error 400 | PASS |
| 17 | POST body over 16 KiB returns 413 | PASS |
| 18 | GET unknown route returns JSON 404 | PASS |
| 19 | DELETE existing todo returns empty 204 | PASS |
| 20 | GET deleted todo returns 404 | PASS |
| 21 | DELETE same todo again returns 404 | PASS |
| 22 | GET final list is empty | PASS |

## Nhật ký tool MCP

| Thứ tự | Tool | Kết quả |
| :--- | :--- | :--- |
| 1 | `workspace_create` | Thành công |
| 2 | `file_write` | Thành công |
| 3 | `file_write` | Thành công |
| 4 | `file_write` | Thành công |
| 5 | `file_write` | Thành công |
| 6 | `file_write` | Thành công |
| 7 | `file_write` | Thành công |
| 8 | `sandbox_start` | Thành công |
| 9 | `command_run` | exit_code=0; sh setup-node.sh |
| 10 | `command_run` | exit_code=0; export PATH=/tmp/skc-node/bin:$PATH; npm ci --ignore-scripts --no-audit --no-fund |
| 11 | `command_run` | exit_code=0; export PATH=/tmp/skc-node/bin:$PATH; npm test |
| 12 | `sync_pull` | Thành công |
| 13 | `file_read` | Thành công |
| 14 | `file_read` | Thành công |
| 15 | `sandbox_stop` | Thành công |
| 16 | `file_read` | Thành công |
| 17 | `file_list` | Thành công |

## File bàn giao

[Mã API](../../../examples/express-api/app.js) · [Bộ test](../../../examples/express-api/test/api.test.js) · [Hướng dẫn chạy](../../../examples/express-api/README.md)

[Log test gốc](test-output.txt) · [Kết quả từng HTTP request](test-results.json) · [Tool calls JSON](tool-calls.json) · [Tool calls JSONL](tool-calls.jsonl)

Chạy lại tại gốc repo, khi gateway Docker đang mở:

```bash
python3 scripts/demo_express.py
```

Lượt chạy đầu dùng npm install để tạo lockfile cũng đạt 22/22; lượt xác nhận ở báo cáo này dùng npm ci. Không cộng hai lượt thành 44 test khác nhau.
Đây là bộ test ứng dụng Express; không cộng vào kết quả pytest của nền tảng đã báo trước đó.

Tham khảo [cài đặt Express chính thức](https://expressjs.com/en/starter/installing/).
