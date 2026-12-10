# Báo cáo MVP OpenCode MCP Automation Testing

**Ngày 10/12/2026.** Đã triển khai module [mcp-testing](../../../mcp-testing/README.md)
và chuyển job agent trong GitHub Actions sang OpenCode. Module dùng native MCP client
của OpenCode, không tạo thêm MCP server, relay, client hay agent framework.

## Công việc đã hoàn thành

| Thành phần | Kết quả |
| :--- | :--- |
| OpenCode config | Tương thích OpenCode 2.4.5; endpoint/key/model từ environment; hỗ trợ Bearer token riêng cho MCP. |
| Custom agent | Primary agent mcp-tester; đọc scenario attachment; chỉ được gọi tool trong allowlist sinh cho từng case. Không sửa source hoặc expected results, không shell/web/subagent. |
| Scenario management | JSON tách Integration, Automation, Acceptance; có expected calls/arguments/output/error, capture ID, timeout, severity, setup/cleanup. |
| Runner và assertions | Một CLI run mỗi case, native discovery/tool calling; đối chiếu event tool_use thực tế về tên, arguments, thứ tự, output/schema và error code. Không lấy lời model báo PASS làm kết luận. |
| Reports và gate | JSON, JUnit XML, summary; ghi expected/actual, duration, tool history, category lỗi. Exit 0/1/2 cho đạt/test fail/lỗi cấu hình hoặc hạ tầng. |
| CI integration | Giữ Autotest/Integration hiện có; job OpenCode deploy gateway test → health → scenarios → cleanup → artifact. Hỗ trợ reusable workflow nhận staging URL sau job deploy. |
| Scope và credentials | Target phải có environment/host allowlist; state OpenCode tạm ngoài artifact; key được redact. Không chạy UI, unit test, code review hoặc sửa source bằng runtime agent. |

## Kết quả thực thi mới nhất

Lượt OpenCode thật dùng Viettel Gateway, model **zai-org/GLM-5.3-Flash**, kết nối trực
tiếp gateway Docker riêng của project. **7/7 ca bắt buộc PASS**, 1 ca auth SKIPPED,
0 FAIL/ERROR. Quality gate **exit 0**, thời gian **129.328 giây**.

| Case | Kịch bản | Kết quả |
| :--- | :--- | :--- |
| MCP_INT_001 | Kết nối/initialize/discovery, tạo workspace và kiểm tra STANDBY | PASS |
| MCP_INT_002 | Session không tồn tại trả session_not_found | PASS |
| MCP_INT_003 | Truy cập MCP không xác thực phải bị từ chối | SKIPPED, target hiện chưa bật auth |
| MCP_AUTO_001 | Ghi, đọc, sửa và đọc lại file; giữ đúng session ID và nội dung | PASS |
| MCP_AUTO_002 | conflict_policy không hợp lệ | PASS, invalid_request đúng kỳ vọng |
| MCP_AUTO_003 | Chặn đường dẫn ../../escape.txt | PASS, invalid_path đúng kỳ vọng |
| MCP_AUTO_004 | Bỏ required parameter path của file_read | PASS, native input validation báo Missing key; không khẳng định request sai đã tới server |
| MCP_ACC_001 | Python tính tổng 55 → sửa hệ số → tự push → chạy ra 110 → pull → stop → đọc file | PASS |

Ghi nhận **27 native tool events**, trong đó có một yêu cầu bị native input validation
từ chối, và **34 logical model steps**. Không cộng các event/steps thành testcase.

Backend regression: **273/273 pytest PASS**, 0 fail/error/skip. Nhóm kiểm tra runner,
pipeline và agent có **66/66 PASS**, đã nằm trong tổng 273. Ruff, actionlint v1.7.12,
generator kịch bản và kiểm tra liên kết tài liệu đều đạt.

Hai gateway test đã được dừng và cleanup báo không lỗi. Tài nguyên chỉ được dọn theo
session của database test riêng; không đụng gateway/data đang dùng của người dùng.

## Lỗi đã phát hiện và cách xử lý

Lượt xác nhận trước đó có tool calls/output đúng nhưng báo FAIL do model trả JSON
hợp lệ kèm lời dẫn; parser lúc đó chưa nhận được object. Đã bổ sung đọc một JSON
report hoàn chỉnh ở cuối câu trả lời, đồng thời vẫn kiểm tra toàn bộ native tool
events bằng assertions. Giữ [báo cáo FAIL trước sửa](parser-before-fix/summary.md).
Lượt mới sau sửa đạt exit 0; không retry để ghi đè hoặc che kết quả cũ.

Đã có regression cho thiếu/thừa/sai thứ tự tool, arguments sai/thiếu, output sai,
event malformed/incomplete/trùng mâu thuẫn, model tự báo PASS nhưng thiếu bằng chứng,
step budget, key redaction, cleanup chỉ xử lý session đã quan sát và không lặp stop.
Lỗi key của LLM không được dùng làm bằng chứng MCP auth đã chặn truy cập.

## Trạng thái và giới hạn

- Workflow đã được cấu hình tại working tree, **chưa push hoặc chạy phiên bản mới
  trên GitHub**. Cần secret LLM_API_KEY hoặc VIETTEL_API_KEY, rồi push workflow.
- Repo chưa có deploy staging thực tế; CI mặc định build/deploy gateway riêng.
  Deployment bên ngoài có thể gọi reusable workflow với needs: deploy và staging URL.
- Config api_key của gateway hiện chưa được nối vào middleware auth. Chưa xác nhận
  authentication/authorization hoặc RBAC trên staging; ca auth skip không tính coverage.
- Discovery/initialize do native OpenCode thực hiện, được xác nhận qua tool execution;
  chưa phải bộ packet-level MCP conformance. Lỗi param được xác nhận ở runtime boundary.
- Model steps và timeout có giới hạn; số HTTP retry/chi phí nội bộ provider không được
  CLI công bố. Runner không tự retry case hoặc replay side effects.
- Acceptance tự động hỗ trợ UAT; nghiệm thu của người dùng vẫn chưa thực hiện.

## Minh chứng

- [Summary lượt đạt](confirmed/summary.md), [JSON](confirmed/report.json), [JUnit](confirmed/junit.xml).
- [Native events của acceptance](confirmed/MCP_ACC_001/events.jsonl).
- [Expected versus actual acceptance](confirmed/MCP_ACC_001/result.json).
- [Native error khi thiếu required parameter](confirmed/MCP_AUTO_004/result.json).
- [Backend regression](backend/summary.md), [JUnit nhóm runner/pipeline](unit/pytest.xml).
- [Thiếu cấu hình trả exit 2](missing-configuration/summary.md).
- [Cleanup deployment đầu](cleanup-pilot.json), [cleanup deployment cuối](cleanup-final.json).
- [Đối chiếu độc lập container, volume và PID sau cleanup](cleanup-audit.json).
- [Workflow](../../../.github/workflows/agent-e2e.yml), [hướng dẫn cấu hình và giới hạn](../../../mcp-testing/README.md).
