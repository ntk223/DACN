# Tích hợp agent vào CI — 10/12/2026

Đã xây dựng tại workspace: **Autotest → Integration test → Agent E2E** trên main.
Agent dùng Codex Action, gọi MCP để chạy kịch bản AG-01; verifier quyết định PASS/FAIL.
PR/nhánh khác chạy hai job xác định. Chưa kiểm thử giao diện.

| Kiểm chứng thực tế tại local | Kết quả | Bằng chứng |
| :--- | :--- | :--- |
| Backend không cần Docker, gồm 14 test mới cho agent CI | 237/237 PASS; 0 fail/error/skip | [Summary](backend/summary.md), [JUnit](backend/core/pytest.xml) |
| Nhóm pipeline/agent CI, đã nằm trong 237 test | 30/30 PASS; không cộng thêm vào tổng | [JUnit](unit/pytest.xml) |
| Codex thật → MCP relay → HTTP gateway → Docker | 12/12 điều kiện; 14 tool calls | [Report](agent-local/report.md), [tool calls](agent-local/tool-calls.json), [audit](agent-local/mcp-audit.jsonl) |
| Bootstrap/config TOML cuối cùng → stdio relay → Docker bằng SDK | 12/12 điều kiện; chỉ là smoke hạ tầng, không phải AI agent | [Report](config-smoke-sdk/report.md) |
| Thiếu API key | Đúng kỳ vọng: exit 1, BLOCKED, không có điều kiện PASS | [Report](missing-key/report.md) |
| Ruff; actionlint v1.7.12; generator --check; git diff --check | PASS | Lệnh ở cuối báo cáo |

Agent tạo workspace, ghi app.py/input.json, chạy tổng 55, pull/đọc kết quả; sửa
MULTIPLIER thành 2 rồi chạy ra 110, pull, stop và đọc file sau stop. Verifier đối chiếu
stdout, VFS/HTTP download, DB STANDBY và xác nhận container/volume đã được dọn trước
cleanup dự phòng. Không lấy lời agent tự báo thành công làm PASS.

Codex local đã kiểm chứng luồng MCP bằng cấu hình truyền qua CLI. Codex Action hiện
chặn override MCP/features trong codex-args khi bảo vệ credential, nên bản CI cuối
ghi cấu hình TOML vào codex-home riêng, để action thêm proxy xác thực. Smoke SDK đã
đọc và chạy chính cấu hình TOML này. Phần xác thực/action trên GitHub chưa được chạy.

Lượt backend đầu tiên trong môi trường thực thi hạn chế bị timeout sau 300 giây,
không sinh JUnit và được giữ là FAIL: [bằng chứng](restricted-timeout/summary.md).
Chạy lại ngoài môi trường hạn chế đạt 237/237 như bảng; không đổi test thành skip.

Đây là kiểm chứng working tree chưa commit trên nền 6a854f8, không phải kết quả
GitHub Actions mới. Chưa push workflow mới. Lượt này không chạy lại toàn bộ 9 test
Docker hoặc 22/88 test ứng dụng; không cộng kết quả cũ vào lượt kiểm chứng này.
AG-02…AG-05 và UAT vẫn chưa hoàn thành.

Để chạy GitHub: thêm repository Actions secret OPENAI_API_KEY có quota/model phù hợp,
push thay đổi lên main, rồi xem job Agent E2E hoặc chạy workflow Agent E2E thủ công.
Không dùng auth.json cá nhân cho repo public. Hướng dẫn:
[Pipeline README](../../testing/README.md#5-agent-e2e),
[OpenAI Docs](https://learn.chatgpt.com/docs/github-action).

Các lệnh kiểm chứng đã dùng (Python từ môi trường khóa):

```bash
python -m pytest tests/test_agent_ci.py tests/test_pipeline.py -q
python scripts/verify.py --suite core --output-dir artifacts/agent-ci-core-final
python scripts/generate_test_scenarios.py --check
python -m ruff check scripts/agent_ci.py scripts/agent_mcp_relay.py tests/test_agent_ci.py tests/test_pipeline.py
actionlint -shellcheck= .github/workflows/test.yml .github/workflows/agent-e2e.yml
git diff --check
```
