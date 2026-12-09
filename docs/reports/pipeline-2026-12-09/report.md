# Báo cáo triển khai pipeline kiểm thử v1

**Ngày: 09/12/2026. Pipeline local đã chạy đạt; workflow GitHub Actions đã tạo, chưa chạy trên GitHub.**

## Đã xây dựng

- `make verify`: lint/build → pytest core → build image → integration Docker/MCP → Express/Python API → cleanup → báo cáo.
- Dependency nền tảng được khóa bằng uv.lock; workload Python khóa cả dependency/hash; Node demo ghim phiên bản.
- Gateway/database/cổng và tài nguyên Docker riêng từng run; không phụ thuộc gateway localhost:8000 đang mở.
- Báo FAIL khi skip/no tests/missing test bắt buộc, lỗi lệnh, thiếu hạ tầng hoặc artifact không hợp lệ.
- Markdown/JSON/JUnit, log tool, runtime/image ID, commit và hash source/lockfile.
- Workflow CI cho PR/push/chạy thủ công; workflow agent riêng chạy trên main và runner đã cấu hình.
- Checklist UAT và ma trận những yêu cầu chưa đủ bằng chứng.

## Kết quả kiểm chứng

| Lượt | Kết quả | Pytest nền tảng | Express | Python API | Báo cáo |
| :--- | :--- | :--- | :--- | :--- | :--- |
| Local 1 | PASS | 237/237 | 22/22 | 88/88 | [Chi tiết](run-1/summary.md) |
| Local 2 | PASS | 237/237 | 22/22 | 88/88 | [Chi tiết](run-2/summary.md) |
| Local 3 | PASS | 237/237 | 22/22 | 88/88 | [Chi tiết](run-3/summary.md) |

Ba lượt có database/cổng/tài nguyên test riêng; đã cài hai môi trường Python mới từ lockfile.
Lượt cuối kiểm chứng Node ghim phiên bản và workload Python cài bằng hash. Các lượt trước/sau là tiến trình hoàn thiện pipeline; không tuyên bố ba lượt chạy trên cùng hash source.
237 = 221 test hiện có + 16 test bảo vệ tính đúng của pipeline; gồm core 228 và Docker 9.
Không cộng test ứng dụng hoặc điều kiện E2E vào số pytest. Không cộng lượt chạy lặp thành số test khác nhau.

- [Agent E2E](agent/summary.md): **12/12 điều kiện**, agent Codex thật qua MCP, tool trace và verifier độc lập.
- [Lỗi có chủ đích](expected-failure/summary.md): image không tồn tại → exit 1, docker BLOCKED, bước sau NOT_RUN; cleanup và báo cáo vẫn thực hiện.
- Test chống skip thực sự gọi một tiến trình pytest có test skip và xác nhận exit 1, không chỉ giả lập trạng thái.
- Ruff, TypeScript/Vite build đạt; core có 3 cảnh báo deprecation thư viện/MCP, không phải fail.

## Minh chứng lượt cuối

[JUnit core](run-3/core/pytest.xml) · [JUnit Docker](run-3/integration/pytest.xml) · [E2E SDK](run-3/integration/mcp-e2e/report.json)

[Express: từng HTTP request](run-3/express/test-results.json) · [Python API: từng HTTP request](run-3/python_api/test-results.json)

[MCP Express](run-3/express/tool-calls.jsonl) · [MCP Python](run-3/python_api/tool-calls.jsonl) · [MCP agent](agent/tool-calls.json)

[Metadata](run-3/summary.json) · [Hash source](run-3/source-manifest.json)

## Chạy lại

```bash
uv sync --frozen --extra test --extra docker
uv run --frozen --extra test --extra docker make verify
# Agent cần Codex đã đăng nhập
uv run --frozen --extra test --extra docker make verify-agent
```

[Hướng dẫn chi tiết](../../testing/README.md) · [Checklist UAT](../../testing/uat-checklist.md) · [Ma trận kiểm chứng](../../testing/test-matrix.md)

## Phần còn cần xác nhận

- Code/workflow mới đang ở working tree, chưa commit/push. Commit metadata là mốc cha be9e6b6, không phải commit chứa toàn bộ pipeline mới.
- Chưa có kết quả GitHub Actions hosted; cần push và quan sát run thật.
- Workflow agent cần runner mang label sandbox-kit-agent, Docker/uv/Python/Codex và tài khoản hợp lệ; không đưa credential vào repo.
- UAT chưa được thực hiện/xác nhận; checklist giữ trạng thái chưa thực hiện.
- Chưa tuyên bố đầy đủ A1–A7: upload đúng 50 MB, toàn bộ scheduler orphan Docker và ánh xạ case chuẩn hai provider còn cần bổ sung theo ma trận.
- Chưa triển khai production hoặc tự phê duyệt nghiệm thu.
