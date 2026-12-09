# Báo cáo server Python và kiểm thử API trong sandbox

**Ngày kiểm chứng: 09/12/2026. Kết quả: 88/88 kịch bản đạt; 275 request HTTP.**

## Hệ thống đã chạy

- Workload: API sản phẩm, tồn kho, đơn hàng và thống kê bằng FastAPI + SQLite.
- Server là tiến trình Python riêng chạy Uvicorn, test gửi request HTTP thật; không mock, không dùng TestClient.
- Python: `3.12.16`; FastAPI: `0.141.1`; Uvicorn: `0.52.4`.
- Container: `skc-18520fee45`; hostname: `54b8dbf5ecb5`; Docker marker: `true`; cwd: `/workspace`.
- Workspace: `87a83d30341c`; session: `8a75e46676f74de38ffafe08e0c2476d`.
- Nội bộ sandbox: `http://127.0.0.1:8080`; không publish cổng này ra host.
- Sau test giữ API RUNNING; TTL sandbox hết lúc **23:16:23 ngày 09/12/2026 (UTC+7)** nếu không gia hạn.
- Gateway quản trị: http://127.0.0.1:8000/admin/. Chọn workspace trên và dùng khung chạy lệnh sandbox để gọi curl.

## Kết quả

| Nhóm | Đạt / Tổng |
| :--- | :--- |
| Service | 6/6 |
| Validation | 57/57 |
| Product CRUD | 9/9 |
| Search/pagination | 5/5 |
| Orders | 8/8 |
| Concurrency | 2/2 |
| Persistence | 1/1 |
| **Tổng** | **88/88** |

- Failed: **0**; skipped: **0**. Thời gian chạy server/test/restart: **2,714 giây**, không gồm cài dependency và thao tác MCP.
- **275 request** do bộ test ghi lại. Health readiness và probe riêng sau test không tính vào con số này.
- **14 lời gọi MCP**: tạo workspace, ghi 4 file, bật sandbox, cài dependency, chạy test, pull, đọc báo cáo/log, probe và xem trạng thái.
- Lỗi HTTP 404/405/409/422 trong các case âm là kết quả mong đợi và đã được assert, không phải test thất bại.
- Nền mã tại thời điểm chạy là commit `be9e6b66cd42faa824564d22c284be1337514f4a`; workload Python mới đang ở working tree, chưa commit/push.

## Các kiểm tra đáng chú ý

1. CRUD: đúng status code, nội dung và Location; SKU trùng bị từ chối; các lần ghi sai không thay dữ liệu.
2. Validation: thiếu/thừa trường, null, chuỗi rỗng, boolean/float/string thay số nguyên, giá/tồn kho ngoài biên, ID/query sai và JSON hỏng.
3. Tìm kiếm/phân trang: kết quả có thứ tự, không trùng giữa trang; ký tự % được tìm như văn bản; chuỗi giống SQL không mở rộng kết quả.
4. Đơn hàng: tính tiền, trừ tồn cùng transaction, từ chối thiếu hàng, giá đơn cũ không đổi khi sửa giá sản phẩm.
5. Retry: cùng request_key không tạo đơn/trừ kho lần hai; dùng key cho yêu cầu khác trả 409.
6. Đồng thời: **15 lượt mua, stock=5 → 5 đơn mới + 10 lỗi hết hàng**, tồn cuối bằng 0.
7. Đồng thời: **10 request cùng key → 1 đơn mới + 9 trả đơn cũ**, tồn chỉ giảm một lần.
8. Restart tiến trình API: PID đổi; sản phẩm, đơn, tồn và doanh thu giữ nguyên trong SQLite.
9. Báo cáo được pull về VFS; probe sau test xác nhận API vẫn hoạt động.

## Toàn bộ kịch bản

| STT | Nhóm | Kịch bản | Kết quả |
| :--- | :--- | :--- | :--- |
| 1 | Service | Health checks server and SQLite | PASS |
| 2 | Service | Initial inventory and orders are empty | PASS |
| 3 | Service | OpenAPI lists product and order contracts | PASS |
| 4 | Service | Swagger documentation is served | PASS |
| 5 | Service | Unknown route returns 404 | PASS |
| 6 | Service | Unsupported method returns 405 | PASS |
| 7 | Validation | Malformed JSON is rejected | PASS |
| 8 | Validation | Array instead of object is rejected | PASS |
| 9 | Product CRUD | Create returns 201, trimmed name and Location | PASS |
| 10 | Product CRUD | Minimum price and zero stock are accepted | PASS |
| 11 | Product CRUD | Maximum allowed field values are accepted | PASS |
| 12 | Product CRUD | Duplicate SKU returns 409 without replacing data | PASS |
| 13 | Validation | Reject product: empty name; database unchanged | PASS |
| 14 | Validation | Reject product: whitespace name; database unchanged | PASS |
| 15 | Validation | Reject product: name longer than 100; database unchanged | PASS |
| 16 | Validation | Reject product: numeric name; database unchanged | PASS |
| 17 | Validation | Reject product: null name; database unchanged | PASS |
| 18 | Validation | Reject product: lowercase SKU; database unchanged | PASS |
| 19 | Validation | Reject product: SKU with slash; database unchanged | PASS |
| 20 | Validation | Reject product: SKU longer than 40; database unchanged | PASS |
| 21 | Validation | Reject product: empty SKU; database unchanged | PASS |
| 22 | Validation | Reject product: null SKU; database unchanged | PASS |
| 23 | Validation | Reject product: zero price; database unchanged | PASS |
| 24 | Validation | Reject product: negative price; database unchanged | PASS |
| 25 | Validation | Reject product: float price; database unchanged | PASS |
| 26 | Validation | Reject product: string price; database unchanged | PASS |
| 27 | Validation | Reject product: boolean price; database unchanged | PASS |
| 28 | Validation | Reject product: price above maximum; database unchanged | PASS |
| 29 | Validation | Reject product: negative stock; database unchanged | PASS |
| 30 | Validation | Reject product: float stock; database unchanged | PASS |
| 31 | Validation | Reject product: string stock; database unchanged | PASS |
| 32 | Validation | Reject product: boolean stock; database unchanged | PASS |
| 33 | Validation | Reject product: stock above maximum; database unchanged | PASS |
| 34 | Validation | Reject product: extra field; database unchanged | PASS |
| 35 | Validation | Reject product missing sku | PASS |
| 36 | Validation | Reject product missing name | PASS |
| 37 | Validation | Reject product missing price | PASS |
| 38 | Validation | Reject product missing stock | PASS |
| 39 | Validation | Reject invalid product ID: abc | PASS |
| 40 | Validation | Reject invalid product ID: 0 | PASS |
| 41 | Validation | Reject invalid product ID: -1 | PASS |
| 42 | Validation | Reject invalid product ID: 1.5 | PASS |
| 43 | Product CRUD | Unknown product ID returns 404 | PASS |
| 44 | Product CRUD | Patch updates only requested fields | PASS |
| 45 | Product CRUD | Patch updates price and stock together | PASS |
| 46 | Validation | Reject empty patch; product unchanged | PASS |
| 47 | Validation | Reject explicit null; product unchanged | PASS |
| 48 | Validation | Reject negative stock; product unchanged | PASS |
| 49 | Validation | Reject boolean stock; product unchanged | PASS |
| 50 | Validation | Reject zero price; product unchanged | PASS |
| 51 | Validation | Reject blank name; product unchanged | PASS |
| 52 | Validation | Reject attempt to change immutable SKU; product unchanged | PASS |
| 53 | Validation | Reject valid and unknown field together; product unchanged | PASS |
| 54 | Product CRUD | Patch unknown product returns 404 | PASS |
| 55 | Search/pagination | Search is case-insensitive for ASCII names | PASS |
| 56 | Search/pagination | Percent wildcard is treated as literal text | PASS |
| 57 | Search/pagination | SQL-looking search cannot change query or data | PASS |
| 58 | Search/pagination | Two pages are ordered, complete and non-overlapping | PASS |
| 59 | Search/pagination | Offset beyond results returns an empty page | PASS |
| 60 | Validation | Reject query limit=0 | PASS |
| 61 | Validation | Reject query limit=101 | PASS |
| 62 | Validation | Reject query limit=text | PASS |
| 63 | Validation | Reject query offset=-1 | PASS |
| 64 | Validation | Reject query offset=1.5 | PASS |
| 65 | Orders | Order calculates total, reduces stock and returns Location | PASS |
| 66 | Orders | Insufficient stock returns 409 with no order or stock change | PASS |
| 67 | Orders | Retry same request key returns same order without decrementing twice | PASS |
| 68 | Orders | Reusing request key with a different quantity returns 409 | PASS |
| 69 | Orders | Order retains original price after product price changes | PASS |
| 70 | Orders | Delete a product referenced by orders returns 409 | PASS |
| 71 | Orders | Unknown product in order returns 404 | PASS |
| 72 | Orders | Unknown order returns 404 | PASS |
| 73 | Validation | Reject order zero quantity; database unchanged | PASS |
| 74 | Validation | Reject order negative quantity; database unchanged | PASS |
| 75 | Validation | Reject order float quantity; database unchanged | PASS |
| 76 | Validation | Reject order string quantity; database unchanged | PASS |
| 77 | Validation | Reject order boolean quantity; database unchanged | PASS |
| 78 | Validation | Reject order quantity over 1000; database unchanged | PASS |
| 79 | Validation | Reject order zero product ID; database unchanged | PASS |
| 80 | Validation | Reject order boolean product ID; database unchanged | PASS |
| 81 | Validation | Reject order short request key; database unchanged | PASS |
| 82 | Validation | Reject order long request key; database unchanged | PASS |
| 83 | Validation | Reject order invalid request key; database unchanged | PASS |
| 84 | Validation | Reject order unknown order field; database unchanged | PASS |
| 85 | Concurrency | 15 simultaneous purchases for stock 5: exactly 5 orders, no overselling | PASS |
| 86 | Concurrency | 10 concurrent retries with one key create only one order | PASS |
| 87 | Product CRUD | Delete returns 204; subsequent read and delete return 404 | PASS |
| 88 | Persistence | Restart Python server preserves product, order and inventory totals | PASS |

## Nhật ký MCP

| Thứ tự | Tool | Thời lượng (ms) |
| :--- | :--- | :--- |
| 1 | `workspace_create` | 37.617 |
| 2 | `file_write` | 14.693 |
| 3 | `file_write` | 10.067 |
| 4 | `file_write` | 10.15 |
| 5 | `file_write` | 22.847 |
| 6 | `sandbox_start` | 1107.702 |
| 7 | `command_run` | 6212.083 |
| 8 | `command_run` | 2935.375 |
| 9 | `sync_pull` | 33.382 |
| 10 | `file_read` | 21.303 |
| 11 | `file_read` | 9.828 |
| 12 | `file_read` | 9.836 |
| 13 | `command_run` | 115.039 |
| 14 | `sandbox_status` | 14.924 |

## Cách xem và chạy lại

Chọn workspace `87a83d30341c` trong giao diện rồi chạy trong sandbox:

```bash
curl http://127.0.0.1:8080/health
curl http://127.0.0.1:8080/api/stats
curl 'http://127.0.0.1:8080/api/products?limit=5'
```

Chạy lại toàn bộ trên workspace mới, từ gốc repository:

```bash
python3 scripts/demo_python_api.py --keep-running
```

[Mã API](../../../examples/python-api/app.py) · [Bộ test](../../../examples/python-api/test_api.py) · [Hướng dẫn](../../../examples/python-api/README.md)

[Log test gốc](test-output.txt) · [Từng HTTP request/response](test-results.json) · [Server log](api-server.log) · [Log MCP JSON](tool-calls.json) · [Log MCP JSONL](tool-calls.jsonl) · [Probe sau test](live-probe.txt)

## Giới hạn kết luận

- Đây là bộ test ứng dụng mẫu trong sandbox, không cộng vào số pytest của nền tảng và không phải kết quả pipeline CI.
- Không phải load benchmark; số request đồng thời nhỏ để kiểm tra tính đúng đắn.
- Kiểm tra restart là restart tiến trình API trong container còn sống; chưa phải phục hồi khi host/container mất.
- SQLite ở /tmp trong container: không giữ qua xóa sandbox. Mã nguồn và báo cáo đã được lưu VFS.
- Ứng dụng demo chưa có xác thực/phân quyền; chỉ lắng nghe localhost của container.

Tham khảo [FastAPI body validation](https://fastapi.tiangolo.com/tutorial/body-fields/) và [Pydantic strict mode](https://pydantic.dev/docs/validation/latest/concepts/strict_mode/).
