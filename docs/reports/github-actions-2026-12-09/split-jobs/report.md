# CI đã tách Autotest và Integration test

**Kết quả: SUCCESS trên GitHub Actions.**

- [Xem workflow run](https://github.com/ntk223/DACN/actions/runs/48352619115).
- Commit: `6a854f864c1581064254560a8fe5a7d0cf83b0de`; nhánh `main`.
- Phạm vi: backend/MCP; loại test giao diện, vẫn kiểm tra biên dịch frontend.

| Job | Nội dung | Kết quả | Artifact |
| :--- | :--- | :--- | :--- |
| Autotest | Ruff/build + backend không cần Docker (`--suite autotest`) | SUCCESS | `autotest-48352619115-1` |
| Integration test | Docker/MCP + Express/Python API (`--suite integration`) | SUCCESS | `integration-test-48352619115-1` |

Đã đối chiếu timestamp: Integration test chỉ bắt đầu sau khi Autotest hoàn tất. Mỗi job có summary và artifact riêng; artifact được giữ 14 ngày.

Kiểm chứng local của nhánh Autotest: 223 pytest đạt. Nhánh integration giữ 9 test Docker, 22 Express và 88 Python API. Số liệu chi tiết của lượt GitHub xem summary/JUnit trong từng artifact.

Workflow agent E2E vẫn tách riêng và chỉ kích hoạt thủ công, không chạy trong hai job này.

[Run metadata](run.json) · [Job/step metadata](jobs.json) · [Artifact metadata](artifacts.json)
