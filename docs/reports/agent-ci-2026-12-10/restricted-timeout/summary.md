# Pipeline kiểm thử Sandbox Kit Clone

- Run: `20261209T171435Z-d707a078`; suite: `core`.
- Commit: `6a854f864c1581064254560a8fe5a7d0cf83b0de`; working tree dirty: `True`.
- Kết quả: **FAIL**.

| Bước | Trạng thái | Số liệu | Log |
| :--- | :--- | :--- | :--- |
| core | FAIL | — | [log](logs/core.log) |
| cleanup | PASS | — | [log](logs/cleanup.log) |

Lỗi `core`: TimeoutExpired: Command '['/home/ntkien/VDT-2026/sandbox-kit-clone/.run/pipeline-clean-final/bin/python', '-m', 'pytest', 'tests/', '-q', '-m', 'not docker', '--strict-infrastructure', '--ignore=tests/test_admin_ui.py', '--junitxml=/home/ntkien/VDT-2026/sandbox-kit-clone/artifacts/agent-ci-core/core/pytest.xml', '--basetemp=/home/ntkien/VDT-2026/sandbox-kit-clone/artifacts/agent-ci-core/core/tmp']' timed out after 300 seconds


## Phân loại số liệu


Không cộng điều kiện E2E hoặc test ứng dụng vào số pytest nền tảng.
Một suite riêng không chứng minh toàn bộ pipeline đã đạt. UAT cần người nghiệm thu xác nhận.
BLOCKED/NOT_RUN ở bước bắt buộc làm kết quả tổng không đạt.
Chi tiết môi trường, image ID, thời lượng và lỗi: [summary.json](summary.json).
