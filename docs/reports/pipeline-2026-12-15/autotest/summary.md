# Pipeline kiểm thử Sandbox Kit Clone

- Run: `20261215T020714Z-8281bf1b`; suite: `autotest`.
- Commit: `961dc140b402661f50db590f6dfdad1b0e86f148`; working tree dirty: `True`.
- Kết quả: **PASS**.

| Bước | Trạng thái | Số liệu | Log |
| :--- | :--- | :--- | :--- |
| quality | PASS | — | [log](logs/quality.log) |
| core | PASS | 345/345 passed | [log](logs/core.log) |
| cleanup | PASS | — | [log](logs/cleanup.log) |

## Phân loại số liệu

- Pytest nền tảng: **345/345**; failed=0, errors=0, skipped=0.

Không cộng điều kiện E2E hoặc test ứng dụng vào số pytest nền tảng.
Một suite riêng không chứng minh toàn bộ pipeline đã đạt. UAT cần người nghiệm thu xác nhận.
BLOCKED/NOT_RUN ở bước bắt buộc làm kết quả tổng không đạt.
Chi tiết môi trường, image ID, thời lượng và lỗi: [summary.json](summary.json).
