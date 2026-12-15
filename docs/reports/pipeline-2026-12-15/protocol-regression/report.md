# Áp dụng cách tổ chức kiểm thử của OpenSandbox — 15/12/2026

## Đã triển khai

- Thêm `scripts/mcp_regression.py`: thư viện MCP Python gọi tool trên gateway/Docker
  thật, không cần LLM key hoặc SDK riêng. Dùng lại expected đã version hóa; ghi
  `protocol.jsonl`, không tạo giả native agent events.
- Tách job **MCP regression (no LLM)** sau Integration và trước OpenCode. PR/branch
  cũng chạy tầng này; chỉ main chạy thêm hai job LLM hiện có.
- Thêm **System quality gate** luôn kiểm tra kết quả năm job. Chỉ cho phép hai job
  LLM skipped đúng điều kiện PR/branch; job bắt buộc missing/cancelled/skip/fail đều đỏ.
- Giữ nguyên 18 ca OpenCode, 7 frozen cases và campaign mutants của spec-agent.
  Expected outputs, required flags và giới hạn thời gian của các case không thay đổi.

## Kết quả chạy thực tế tại local

| Nhóm | Kết quả | Minh chứng |
| :--- | :--- | :--- |
| MCP protocol regression | **14/14 PASS**, 34.544 giây | [Summary](protocol/regression/summary.md), [JSON](protocol/regression/report.json) |
| Frozen specification qua MCP protocol | **7/7 PASS**, 12.847 giây | [Summary](protocol/spec/summary.md), [JSON](protocol/spec/report.json) |
| Phát hiện lỗi backend cài sẵn | **3/3 DETECTED**, các runner đều exit 1 đúng do output assertion | [Bằng chứng](mutants/proof.json) |
| Autotest | **371/371 pytest PASS**, không failure/error/skip; Ruff và frontend build PASS | [Summary](autotest/summary.md), [JUnit](autotest/core/pytest.xml) |
| Gate job main/PR và required-skip | **3/3 kết quả CLI đúng**: PASS, PASS, FAIL | [Main](final-checks/main-pass/report.json), [PR](final-checks/pr-pass/report.json), [Required skip](final-checks/main-required-skipped/report.json) |
| Replay dữ liệu native OpenCode cũ với oracle được tách dùng chung | **4/4 được chấp nhận**, chỉ là replay offline | [Assertions](final-checks/native-evidence-replay.json) |
| Cleanup | **Không có lỗi** ở gateway chuẩn và cả ba mutant | [Gateway](deployment-cleanup.json), thư mục từng mutant |

Ba lỗi được phát hiện: mất Unicode, file rỗng bị thêm newline, dữ liệu hai workspace
dùng chung storage. Đây là các gateway mutant test riêng; không sửa production để
tạo lỗi. Không coi ba mutants là mutation score của toàn bộ hệ thống.

Các nhóm trên không cộng thành tổng test duy nhất. 14/7 là lượt chạy bằng Python
client; không được tính thành agent PASS. Số pytest 371 bao gồm các unit tests của
runner/gate; không cộng thêm các lượt focused pytest vào số này.

## Lỗi phát hiện khi phát triển runner

Lượt đầu đạt 13/14 regression: ca ACC_001 bị runner gửi object matcher `$json` vào
tham số `content` yêu cầu string. Đây là lỗi runner mới, không phải lỗi sandbox.
Đã chuyển dữ liệu JSON thành chuỗi và bổ sung fixture chương trình Python cố định;
chương trình tính kết quả từ input, không chứa hằng 55/110. Giữ nguyên oracle, thêm
preflight kiểm tra fixture rồi chạy lại toàn bộ 14 + 7 ca.
[Lượt lỗi gốc](earlier-input-fixture-error/regression/report.json) được giữ riêng.

## Trạng thái CI và phạm vi

[CI commit 5f35b84](https://github.com/ntk223/DACN/actions/runs/49453054971), trước khi
thêm tầng protocol: Autotest, Integration và OpenCode regression SUCCESS; spec-agent
FAIL với annotation `MCP_SPEC_007 [agent]`. [Metadata gốc](previous-ci/jobs.json),
[annotation](previous-ci/annotations.json). Cập nhật sau khi đọc artifact: agent
escape sai command dẫn đến SyntaxError; đã sửa phần truyền nhiệm vụ và chạy native
local đạt 7/7 với frozen pack không đổi. [Chẩn đoán và bằng chứng](../spec007-command-delivery/report.md).
Kết quả local không thay thế kết luận CI FAIL cũ.

[CI nhánh bổ sung 49457314143](https://github.com/ntk223/DACN/actions/runs/49457314143)
trên commit **1e6d6e4**, nhánh `codex/opensandbox-testing-pipeline`: **SUCCESS**.

| Job | Kết quả CI |
| :--- | :--- |
| Autotest | SUCCESS |
| Integration test | SUCCESS |
| MCP regression (no LLM) | SUCCESS |
| System quality gate | SUCCESS |
| OpenCode MCP testing | SKIPPED đúng điều kiện nhánh |
| Specification-based regression | SKIPPED đúng điều kiện nhánh |

[Run/jobs/artifact metadata](ci-branch/status.json). Artifacts: `autotest-49457314143-1`,
`integration-test-49457314143-1`, `mcp-protocol-49457314143-1`,
`quality-gate-49457314143-1`. Số đếm 14/7/371 trong bảng local ở trên lấy từ các
report thực tế tại local; không suy ra nội dung artifact CI chưa tải từ metadata.

Nhánh chưa merge main. CI này chứng minh ba tầng không LLM và gate; hai job skipped
không được tính thành agent coverage và không thay thế CI main đang lỗi SPEC_007.
Chưa bao phủ auth/RBAC/UI/UAT. Tầng protocol không có rate limit LLM; phần OpenCode
vẫn phụ thuộc provider. Commit tài liệu sau đó dùng `[skip ci]`, không đổi source test.

[Hướng dẫn triển khai và chạy lại](../../../testing/pipeline-implementation.md).
