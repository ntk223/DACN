# Pipeline kiểm thử Sandbox Kit Clone

- Run: `20261209T160835Z-242620d6`; suite: `integration`.
- Commit: `be9e6b66cd42faa824564d22c284be1337514f4a`; working tree dirty: `True`.
- Kết quả: **FAIL**.

| Bước | Trạng thái | Số liệu | Log |
| :--- | :--- | :--- | :--- |
| docker | BLOCKED | — | [log](logs/docker.log) |
| integration | NOT_RUN | — | — |
| gateway | NOT_RUN | — | — |
| express | NOT_RUN | — | — |
| python_api | NOT_RUN | — | — |
| cleanup | PASS | — | [log](logs/cleanup.log) |

Lỗi `docker`: Sandbox image unavailable: sandbox-kit/intentionally-missing:pipeline-verification


Lỗi `integration`: A required preceding step did not pass


Lỗi `gateway`: A required preceding step did not pass


Lỗi `express`: A required preceding step did not pass


Lỗi `python_api`: A required preceding step did not pass


## Phân loại số liệu


Không cộng điều kiện E2E hoặc test ứng dụng vào số pytest nền tảng.
Một suite riêng không chứng minh toàn bộ pipeline đã đạt. UAT cần người nghiệm thu xác nhận.
BLOCKED/NOT_RUN ở bước bắt buộc làm kết quả tổng không đạt.
Chi tiết môi trường, image ID, thời lượng và lỗi: [summary.json](summary.json).
