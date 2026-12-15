# Báo cáo triển khai pipeline kiểm thử — 15/12/2026

## Kết quả local đã xác nhận

| Nhóm | Kết quả | Minh chứng |
| :--- | :--- | :--- |
| Autotest: Ruff + frontend build + backend | **PASS; 345/345 pytest PASS**, 0 failure/error/skip | [Summary](autotest/summary.md), [JUnit](autotest/core/pytest.xml) |
| Docker/MCP integration | **9/9 PASS** | [JUnit](integration/integration/pytest.xml) |
| Workload Express | **22/22 PASS** | [Test results](integration/express/test-results.json) |
| Workload Python API | **88/88 PASS**, 275 HTTP requests | [Test results](integration/python_api/test-results.json) |
| Goal acceptance qua OpenCode native MCP | **3/3 PASS**, exit 0 | [Summary](goals/summary.md), [JSON](goals/report.json), [JUnit](goals/junit.xml) |
| Cleanup local | **PASS** | [Cleanup](cleanup.json), [audit Docker/PID](cleanup-audit.json) |

Các nhóm trên không được cộng thành một tổng. Lượt focused unit đã lưu là tập con
của backend, không phải test bổ sung để cộng số lượng. Bộ spec-based 7 ca/3 mutants
có minh chứng lịch sử ngày 10/12; kết quả CI mới sẽ được ghi riêng.

## Pipeline đã xây dựng

`main`: **Autotest → Integration → OpenCode MCP → Specification-based regression**.
PR chạy hai job đầu. Job OpenCode chạy 15 regression + 3 goal acceptance (17 required
và một ca auth conditional khi auth chưa bật). Job spec chạy frozen pack 7 ca, rồi
3 backend mutants. Mỗi job dùng môi trường test riêng, readiness, artifact và cleanup.

Workflow `Intentional negative quality gate proof` dùng nhánh `codex/gate-proof/**`:
chạy required case MCP_SPEC_002 trên gateway mutant Unicode. Kết quả đúng của bài
minh chứng là workflow đỏ do assertion MCP sai, exit 1; không dùng continue-on-error.

Mỗi artifact agent có `traceability.md/json` nối yêu cầu → testcase → kết quả trong
run → log thực tế. Test không chạy hoặc auth SKIPPED không được tính là coverage.
Xem [traceability của lượt acceptance](goals/traceability.md).

## Acceptance để agent tự chọn tool

| Ca | Kết quả | Tool events | Giây |
| :--- | :--- | ---: | ---: |
| MCP_GOAL_001 | PASS | 6 | 16.866 |
| MCP_GOAL_002 | PASS | 11 | 69.403 |
| MCP_GOAL_003 | PASS | 9 | 14.257 |

Lượt cuối: **100.703 giây**. Agent nhận mục tiêu nghiệp vụ, không nhận
một chuỗi tool bắt buộc. Oracle chấp nhận các plan hợp lệ tương đương nhưng kiểm
tra dữ liệu, session sở hữu và những quan hệ trước/sau thực sự cần thiết.

- GOAL_001: cập nhật JSON, giữ nguyên trường không liên quan.
- GOAL_002: chương trình tự sinh kết quả **20 → 80**, sau pull/stop vẫn đọc đúng.
- GOAL_003: hai workspace có session/workspace ID riêng, cập nhật A không đổi B.

## Những lỗi phát hiện trong quá trình hoàn thiện

1. Oracle đầu tiên ép ghi file trước khi bật sandbox. Hệ thống vẫn chạy đúng khi
   agent bật sandbox trước rồi ghi file nhờ auto-push. Đã sửa ràng buộc trước/sau,
   thêm regression cho plan hợp lệ này; **không đổi expected 20/80 hoặc yêu cầu persistence**.
   [Bằng chứng gốc](earlier-oracle-correction/MCP_GOAL_002/result.json).
2. Việc di chuyển catalog traceability khi runner đang chạy khiến lượt đầu không
   xuất báo cáo cuối. Đã ổn định catalog trong module và chạy lại toàn bộ; không
   coi lượt lỗi báo cáo là PASS.
3. Agent từng hiểu hai “dự án” thành hai thư mục trong một workspace. Gate giữ FAIL
   đúng do thiếu hai ID sở hữu. Đã làm rõ mục tiêu thành hai workspace độc lập,
   giữ nguyên oracle, chạy lại full acceptance đạt 3/3. Không có auto-retry trong runner.
   [Lượt FAIL giữ nguyên](earlier-agent-failure/report.json).

## Trạng thái CI

Đã push commit `6d2990f` lên `main` và nhánh minh chứng riêng.

- [CI chính 49444603766](https://github.com/ntk223/DACN/actions/runs/49444603766): **FAIL** tại MCP_AUTO_007; Autotest và Integration SUCCESS, job spec bị SKIPPED. Bảng summary do người dùng cung cấp xác nhận **16 PASS, 1 FAIL, 1 auth SKIPPED**, cả 3 goal acceptance PASS.
- [Gate âm 49444713005](https://github.com/ntk223/DACN/actions/runs/49444713005): **FAIL đúng chủ đích**, thời gian **1 phút 06 giây**. Annotation xác nhận `Required MCP tests failed: MCP_SPEC_002 [mcp]`, exit 1. Cleanup, publish summary và upload artifact đều SUCCESS.

Artifact gate âm: `opencode-mcp-gate-proof-49444713005-1`.
[Metadata/annotations](ci-negative/) và ảnh dưới đây xác nhận gate chặn ca bắt buộc.
Đây là gateway mutant riêng trên nhánh thử nghiệm, không phải lỗi production.

![Required MCP assertion làm workflow đỏ](ci-negative-assertion.jpg)

Phiên thao tác chưa đăng nhập GitHub nên không tải được ZIP CI. Số đếm CI ở trên
lấy từ [summary người dùng cung cấp](ci-main-user-summary.json), không lấy từ local.
[Trích đoạn result.json có nguồn rõ ràng](ci-main-failure-excerpt.json) xác nhận
agent chỉ gọi 5/6 tool, thiếu sandbox_status sau sandbox_stop; các assertion command
và stop đều đạt. [Metadata run lỗi](ci-main-first-failure/) được giữ nguyên.

Chỉ làm rõ prompt ca 007 thành sáu bước, giữ nguyên assertions, required, budget
và mọi case khác. [So sánh trước/sau](timeout-prompt-fix/scenario-change.json).
Prompt mới đã chạy native MCP local **PASS đủ 6 tool calls**, có sandbox_status
riêng sau stop; [recheck](timeout-prompt-fix/recheck/summary.md). Unit runner
**43/43 PASS**, là tập con backend. Lượt diagnostic với prompt cũ cũng PASS local,
cho thấy sự không ổn định ở việc agent diễn giải yêu cầu kiểm tra trạng thái.
Không thay thế kết quả CI FAIL cũ bằng kết quả local; đang chuẩn bị chạy CI mới.

## Phạm vi

Auth mặc định còn SKIPPED; chưa xác nhận RBAC. Chưa test UI/UAT. Baseline spec vẫn
cần người nghiệm thu rà soát. Ba mutants là kiểm tra định hướng, không phải mutation
score của toàn bộ source. Acceptance kiểm chứng luồng sử dụng sandbox, không chứng
minh chương trình do agent viết đúng cho mọi input.

[Hướng dẫn pipeline](../../testing/pipeline-implementation.md).
