# Pipeline kiểm thử Sandbox Kit Clone

- Run: `20261215T020532Z-9377e162`; suite: `integration`.
- Commit: `961dc140b402661f50db590f6dfdad1b0e86f148`; working tree dirty: `True`.
- Kết quả: **PASS**.

| Bước | Trạng thái | Số liệu | Log |
| :--- | :--- | :--- | :--- |
| docker | PASS | — | [log](logs/docker.log) |
| integration | PASS | 9/9 passed | [log](logs/integration.log) |
| gateway | PASS | — | [log](logs/gateway.log) |
| express | PASS | 22/22 passed | [log](logs/express.log) |
| python_api | PASS | 88/88 passed | [log](logs/python_api.log) |
| cleanup | PASS | — | [log](logs/cleanup.log) |

## Phân loại số liệu

- Pytest nền tảng: **9/9**; failed=0, errors=0, skipped=0.
- Test ứng dụng trong sandbox: **110/110**; failed=0, errors=0, skipped=0.

Không cộng điều kiện E2E hoặc test ứng dụng vào số pytest nền tảng.
Một suite riêng không chứng minh toàn bộ pipeline đã đạt. UAT cần người nghiệm thu xác nhận.
BLOCKED/NOT_RUN ở bước bắt buộc làm kết quả tổng không đạt.
Chi tiết môi trường, image ID, thời lượng và lỗi: [summary.json](summary.json).
