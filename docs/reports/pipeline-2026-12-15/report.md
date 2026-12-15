# Báo cáo triển khai pipeline kiểm thử — 15/12/2026

Cập nhật bổ sung: [tầng MCP protocol không LLM và quality gate theo cách tổ chức
của OpenSandbox](protocol-regression/report.md). Kết quả local: 14/14 regression,
7/7 frozen spec, phát hiện 3/3 backend mutants; Autotest 371/371. Đây là lượt chạy
mới riêng, không thay thế các kết quả CI/local lịch sử trong báo cáo bên dưới.

Lỗi spec-agent `MCP_SPEC_007` của CI tiếp theo đã được chẩn đoán là agent escape
sai câu lệnh; bản sửa phần truyền nhiệm vụ giữ nguyên frozen pack và đã chạy native
local **7/7 PASS**, Autotest **373/373 PASS**.
[Chi tiết](spec007-command-delivery/report.md).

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
Không thay thế kết quả CI FAIL cũ bằng kết quả local.

### CI sau sửa ca 007 — run 49448355275

[Lượt CI](https://github.com/ntk223/DACN/actions/runs/49448355275) trên commit
`d76690f` có **13 PASS, 4 FAIL, 1 auth SKIPPED**. Ca 007 đã PASS.
Đã đọc trực tiếp artifact người dùng tải về; giữ nguyên [report gốc](ci-main-second-failure/report.json),
[events của bốn ca lỗi](ci-main-second-failure/) và [nguồn/hash](ci-main-second-failure/provenance.json).

| Ca | Bằng chứng nguyên nhân | Thay đổi |
| :--- | :--- | :--- |
| AUTO_002 | 120.182 giây; events và stderr rỗng; 0 model steps/tool calls | Chưa xác định thành phần bị treo; không tăng timeout, không bỏ gate hoặc tự retry |
| AUTO_008 | Thiếu status sau stop; thay `old\n` bằng `updated\n` trong khi ca yêu cầu chính xác `old` → `updated` | Nêu rõ từng lời gọi và tham số trong prompt; giữ nguyên expected |
| AUTO_010 | Thiếu status sau stop; các kết quả conflict đã đối chiếu đều đạt | Nêu rõ lời gọi status riêng; giữ nguyên expected |
| GOAL_002 | Chạy đúng file Python hai lần, đạt output/persistence; bị từ chối vì thêm `pwd && ls -la && cat input.json` | Sửa oracle để cho phép ngữ pháp quan sát chỉ đọc; vẫn bắt buộc hai kết quả từ chính chương trình và chặn ghi giả |

Validator cũng ngừng gán output của `file_read` cho `sandbox_status` khi chuỗi tool
bị lệch: đây là lỗi kế hoạch agent, không phải bằng chứng MCP trả sai schema.
Không thay đổi kết luận FAIL của ca thiếu tool. Summary các lượt sau có chi tiết
assertion thất bại và `failure-details.json` đã redact để dễ chẩn đoán trên Actions.

[Đối chiếu offline](ci-main-second-failure/offline-revalidation.json) với oracle sửa
xác nhận GOAL_002 được chấp nhận, AUTO_008/010 vẫn FAIL; đây **không phải lượt chạy
test mới**. Core pytest sau sửa: **362 PASS**, 9 Docker tests deselected; không cộng
với 345 test của lượt local trước. [JUnit](ci-fix-recheck/core-pytest.xml).

Lượt native OpenCode/MCP sau sửa đạt **4/4 PASS**, exit 0; cleanup gateway PASS.
[Summary](ci-fix-recheck/native-confirmed/summary.md), [raw report/events](ci-fix-recheck/native-confirmed/report.json),
[cleanup](ci-fix-recheck/cleanup.json). Ca 002 PASS với cùng giới hạn 120 giây;
không tái hiện được tình trạng 0 event của CI, chưa khẳng định nguyên nhân gốc.
Một lượt local trước đó dừng vì prompt mới tham chiếu biến session chưa tồn tại;
đã sửa prompt và thêm preflight để chặn lỗi này trước khi chạy agent.
[Bằng chứng lỗi local giữ nguyên](ci-fix-recheck/earlier-prompt-preflight-error/report.json).
Kết quả local này chưa xác nhận toàn bộ pipeline CI đã xanh.

## Phạm vi

Auth mặc định còn SKIPPED; chưa xác nhận RBAC. Chưa test UI/UAT. Baseline spec vẫn
cần người nghiệm thu rà soát. Ba mutants là kiểm tra định hướng, không phải mutation
score của toàn bộ source. Acceptance kiểm chứng luồng sử dụng sandbox, không chứng
minh chương trình do agent viết đúng cho mọi input.

[Hướng dẫn pipeline](../../testing/pipeline-implementation.md).
