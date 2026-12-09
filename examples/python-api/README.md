# Server Python: FastAPI + SQLite trong sandbox

Ứng dụng mẫu quản lý sản phẩm, tồn kho và đơn hàng. API chạy trong tiến trình Python
riêng, được khởi động và kiểm tra qua HTTP thật trong Docker. Không dùng mock hay
FastAPI TestClient trong bộ kiểm chứng này.

## Chạy qua MCP

Khi gateway Docker đã mở, chạy từ gốc repository:

```bash
python3 scripts/demo_python_api.py --keep-running
```

Runner tạo workspace, ghi mã qua MCP, bật sandbox với TTL 1.800 giây, cài dependency
và chạy bộ kiểm thử. Kết quả được pull về VFS và lưu tại `.run/python-api/<run-id>/`.
Log `tool-calls.jsonl` có thứ tự, thời điểm, thời lượng, tham số, kết quả và lỗi transport.

`--keep-running` giữ server ở `127.0.0.1:8080` **bên trong container** sau khi test đạt.
Cổng này không được publish ra máy host. Có thể dùng khung chạy lệnh của sandbox để gọi:

```bash
curl http://127.0.0.1:8080/health
curl http://127.0.0.1:8080/api/stats
curl 'http://127.0.0.1:8080/api/products?limit=5'
```

Không truyền cờ này thì runner dừng sandbox sau test, sau đó đọc lại báo cáo từ VFS.
Sandbox được dọn khi hết TTL; có thể dừng sớm qua giao diện hoặc tool `sandbox_stop`.

## API

| Method | Đường dẫn | Chức năng |
| :--- | :--- | :--- |
| GET | `/health` | Kiểm tra dịch vụ và SQLite |
| POST | `/api/products` | Tạo sản phẩm; SKU duy nhất |
| GET | `/api/products?q=&limit=20&offset=0` | Tìm kiếm và phân trang |
| GET | `/api/products/{id}` | Đọc sản phẩm |
| PATCH | `/api/products/{id}` | Sửa tên, giá, tồn kho |
| DELETE | `/api/products/{id}` | Xóa sản phẩm chưa có đơn hàng |
| POST | `/api/orders` | Tạo đơn và trừ tồn kho trong cùng transaction |
| GET | `/api/orders/{id}` | Đọc đơn hàng |
| GET | `/api/stats` | Số sản phẩm, tổng tồn, số đơn và doanh thu |
| GET | `/openapi.json`, `/docs` | Hợp đồng API và Swagger |

Ví dụ body tạo sản phẩm:

```json
{"sku":"KB-001","name":"Bàn phím cơ","price":350000,"stock":10}
```

Ví dụ body đặt hàng:

```json
{"product_id":1,"quantity":2,"request_key":"order-demo-001"}
```

Giá là số nguyên VND. `request_key` giúp retry không tạo đơn hoặc trừ kho hai lần:
cùng key/cùng yêu cầu trả đơn cũ (200); cùng key/khác yêu cầu trả 409.
Không đủ hàng trả 409. Body sai kiểu/thiếu/thừa trường trả 422.
Không tìm thấy tài nguyên trả 404; phương thức không hỗ trợ trả 405.

## Phạm vi kiểm thử

88 kịch bản gồm: dịch vụ/OpenAPI, CRUD, biên và kiểu dữ liệu, tìm kiếm/phân trang,
nghiệp vụ đơn hàng, request đồng thời và phục hồi sau restart tiến trình Python.
Mỗi test ghi nhận HTTP status, response, thời gian và kỳ vọng trong `test-results.json`.

- 15 lượt mua đồng thời, tồn kho 5: đúng 5 đơn thành công, 10 lỗi hết hàng, không âm kho.
- 10 request đồng thời với cùng key: một đơn mới, chín lần trả lại đơn cũ.
- Restart tiến trình API: sản phẩm, đơn hàng, tồn kho và doanh thu không đổi.

SQLite ở `/tmp/skc-inventory/<run-id>.sqlite` **trong container**: tồn tại qua restart
tiến trình API, không bảo đảm còn sau khi xóa sandbox. Báo cáo và mã nguồn được lưu trong VFS.
Ứng dụng demo chưa có xác thực/phân quyền; chỉ lắng nghe localhost của container.
Kiểm tra đồng thời là kiểm chứng tính đúng đắn nghiệp vụ, chưa phải benchmark tải.

## Chạy trực tiếp bằng Python

```bash
python3 -m pip install --require-hashes -r requirements.lock
python3 test_api.py                 # tự bật server, chạy test rồi tắt
python3 test_api.py --keep-running  # test rồi giữ server mở
```

Để chỉ bật API không chạy test: `python3 serve.py --port 8080`.
FastAPI/Uvicorn/Pydantic được ghim phiên bản trong `requirements.txt`;
`requirements.lock` khóa cả dependency gián tiếp và SHA-256 để pipeline cài tái lập.

Tham khảo [FastAPI body fields](https://fastapi.tiangolo.com/tutorial/body-fields/)
và [Pydantic strict mode](https://pydantic.dev/docs/validation/latest/concepts/strict_mode/).
