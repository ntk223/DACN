# Báo cáo hoàn thiện luồng end-to-end

**Ngày kiểm chứng: 07/12/2026.** Phạm vi: một luồng sử dụng xuyên suốt với
Codex gọi MCP thật và chương trình được thực thi trong Docker.

## Đã xây dựng

- Script `scripts/demo_e2e.py` tự khởi động server, tạo database riêng, chạy kịch bản,
  kiểm chứng kết quả và thu dọn tài nguyên của lần chạy.
- Hai lệnh: `make demo-e2e` dùng agent Codex; `make test-e2e` dùng MCP SDK xác định.
- Ghi lịch sử tool call, kết quả từng điều kiện, log server và báo cáo Markdown/JSON.
- Thêm một regression test HTTP MCP + Docker vào bộ pytest hiện có.

## Kịch bản và kết quả thực tế

| Bước | Thao tác | Kết quả |
| :--- | :--- | :--- |
| 1 | Agent tạo workspace và ghi mã/input qua MCP | Một workspace, hai file `app.py` và `input.json` |
| 2 | Bật sandbox Docker, chạy `python3 app.py` | Exit code 0; tổng 1–10 = **55**; sinh `result.json` |
| 3 | Pull rồi đọc file trong VFS | Nội dung đúng, count = 10, mã lần chạy khớp |
| 4 | Sửa hệ số trong mã bằng `file_edit`, chạy lại | Tự push một file; exit code 0; tổng = **110** |
| 5 | Pull kết quả mới rồi stop với `force=false` | Phiên về STANDBY; container và volume bị xóa |
| 6 | Agent đọc file sau stop; runner download kiểm tra độc lập | Kết quả **110** vẫn còn nguyên trong VFS |

## Số liệu

| Nội dung | Kết quả |
| :--- | :--- |
| E2E bằng Codex thật | **12/12 điều kiện đạt**, 14 lời gọi MCP, **61,17 giây** |
| E2E bằng MCP SDK | **12/12 điều kiện đạt**, 14 lời gọi MCP, **4,04 giây** |
| Toàn bộ pytest sau bổ sung regression test | **221 passed**, 0 failed/errors/skipped, **33,76 giây** |
| Ruff (`src`, `tests`, script mới) | Đạt |

12 điều kiện là các phép kiểm trong một kịch bản, không phải 12 test case pytest.
Regression E2E SDK nằm trong tổng 221 test; lần chạy Codex là lượt kiểm chứng riêng.
Có 3 cảnh báo deprecation từ thư viện/test hiện có. Chưa đánh giá độ ổn định bằng
nhiều lần chạy AI và chưa mở rộng agent sang toàn bộ các nhánh TTL, orphan, crash, quota.

## Minh chứng và cách chạy lại

- [Báo cáo Codex theo từng điều kiện](e2e-evidence-2026-12-07/codex/report.md).
- [Lịch sử tool call Codex](e2e-evidence-2026-12-07/codex/tool-calls.json),
  [sự kiện gốc](e2e-evidence-2026-12-07/codex/agent-events.jsonl),
  [nhiệm vụ giao cho agent](e2e-evidence-2026-12-07/codex/prompt.txt).
- [Báo cáo SDK](e2e-evidence-2026-12-07/sdk/report.md),
  [JUnit XML của 221 test](e2e-evidence-2026-12-07/pytest.xml).
- [Hướng dẫn demo](../tech/e2e-demo.md): chạy **`make demo-e2e`** tại thư mục gốc dự án.

Server demo được tắt và sandbox được dọn sau lần chạy; báo cáo và database riêng
được giữ trong `.run/e2e/<run-id>/`. Kết luận PASS dựa trên dữ liệu kiểm chứng,
không dựa vào lời báo thành công của agent.
