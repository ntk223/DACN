# Pipeline kiểm thử Sandbox Kit Clone

- Run: `20261209T160828Z-7da41232`; suite: `all`.
- Commit: `be9e6b66cd42faa824564d22c284be1337514f4a`; working tree dirty: `True`.
- Kết quả: **PASS**.

| Bước | Trạng thái | Số liệu | Log |
| :--- | :--- | :--- | :--- |
| quality | PASS | — | [log](logs/quality.log) |
| core | PASS | 228/228 passed | [log](logs/core.log) |
| docker | PASS | — | [log](logs/docker.log) |
| integration | PASS | 9/9 passed | [log](logs/integration.log) |
| gateway | PASS | — | [log](logs/gateway.log) |
| express | PASS | 22/22 passed | [log](logs/express.log) |
| python_api | PASS | 88/88 passed | [log](logs/python_api.log) |
| cleanup | PASS | — | [log](logs/cleanup.log) |

## Phân loại số liệu

- Pytest nền tảng: **237/237**; failed=0, errors=0, skipped=0.
- Test ứng dụng trong sandbox: **110/110**; failed=0, errors=0, skipped=0.

Không cộng điều kiện E2E hoặc test ứng dụng vào số pytest nền tảng.
Một suite riêng không chứng minh toàn bộ pipeline đã đạt. UAT cần người nghiệm thu xác nhận.
BLOCKED/NOT_RUN ở bước bắt buộc làm kết quả tổng không đạt.
Chi tiết môi trường, image ID, thời lượng và lỗi: [summary.json](summary.json).
