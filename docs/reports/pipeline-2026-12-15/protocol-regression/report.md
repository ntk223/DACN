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
[annotation](previous-ci/annotations.json). Chưa có expected/actual của lỗi này nên
chưa kết luận nguyên nhân; kết quả protocol local không thay thế CI FAIL.

Workflow sáu job mới đã được bổ sung trong source; cần đọc kết quả đúng commit/run
sau khi push trước khi khẳng định toàn bộ CI đạt. Chưa bao phủ auth/RBAC/UI/UAT.
Tầng protocol không có rate limit LLM; phần OpenCode vẫn phụ thuộc provider.

[Hướng dẫn triển khai và chạy lại](../../../testing/pipeline-implementation.md).
