# Express API chạy trong sandbox

API quản lý công việc, dùng Express 5.3.0 và Node.js 22. Dữ liệu công việc nằm trong
bộ nhớ, được xóa khi tiến trình API khởi động lại. Đây là ví dụ kiểm chứng thực thi
ứng dụng qua MCP, chưa có xác thực hoặc database ứng dụng.

## Các endpoint

| Method | Đường dẫn | Kết quả |
| :--- | :--- | :--- |
| GET | `/health` | 200, trạng thái dịch vụ |
| GET | `/api/todos` | 200, danh sách công việc |
| POST | `/api/todos` | 201, tạo công việc với `{"title":"Học Express"}` |
| GET | `/api/todos/:id` | 200 hoặc 404 |
| PATCH | `/api/todos/:id` | 200, cập nhật bằng `{"completed":true}` |
| DELETE | `/api/todos/:id` | 204, xóa công việc |

ID sai định dạng, title thiếu/rỗng/dài quá 120 ký tự, completed sai kiểu và trường
không hỗ trợ trả 400. JSON hỏng trả JSON lỗi 400; body trên 16 KiB trả 413.

## Chạy trong sandbox qua MCP

Tại gốc dự án, khi gateway Docker đang chạy (`make run-docker`):

```bash
python3 scripts/demo_express.py
```

Runner tạo workspace, ghi mã qua `file_write`, bật sandbox, chạy `setup-node.sh`,
cài dependency, chạy 22 test HTTP bằng Node test runner, pull kết quả về VFS và
stop sandbox. Nó đọc lại báo cáo sau stop để kiểm chứng dữ liệu còn nguyên.
Log tool MCP được ghi ngay sau mỗi lời gọi vào `.run/express-demo/<run-id>/tool-calls.jsonl`.
Thư viện `node_modules` chỉ có trong sandbox, không lưu vào VFS.

`setup-node.sh` tải Node 22.23.5 từ nodejs.org và đối chiếu SHA-256 với checksum do
nodejs.org cung cấp; runtime nằm ở `/tmp/skc-node` trong container. Sandbox cần
truy cập được nodejs.org và registry.npmjs.org để cài dependency lần đầu.
Không thay đổi image sandbox mặc định hoặc Node trên máy host.

## Chạy trực tiếp với Node đã cài

```bash
npm ci
npm test
npm start
```

API lắng nghe `127.0.0.1:3000`. Test dùng HTTP thật trên cổng localhost ngẫu nhiên,
không mock Express và không cần mở cổng container ra host.

```bash
curl http://127.0.0.1:3000/health
curl -X POST http://127.0.0.1:3000/api/todos \
  -H 'Content-Type: application/json' -d '{"title":"Học Express"}'
curl http://127.0.0.1:3000/api/todos
```

`test-results.json` được test runner sinh ra, ghi từng test, HTTP status/response
và thông tin Node, Express, hostname/container. `package-lock.json` giữ phiên bản
dependency để `npm ci` chạy lại được.

Tham khảo [hướng dẫn cài Express](https://expressjs.com/en/starter/installing/).
