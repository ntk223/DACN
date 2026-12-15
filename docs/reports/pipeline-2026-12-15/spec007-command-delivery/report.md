# SPEC_007 — bảo toàn câu lệnh khi truyền cho OpenCode

## Nguyên nhân CI 49453054971 thất bại

[Artifact CI gốc](original-ci/report.json) xác nhận **6 PASS, 1 FAIL**.
Ca `MCP_SPEC_007` có đủ 5 tool calls, nhưng agent thêm backslash vào câu lệnh Python
có nhiều lớp nháy. Sandbox trả `SyntaxError`, exit 1 trong **13 ms**, `timed_out=false`.
Đây là đầu vào agent gửi khác câu lệnh đã chốt; ca này không phải LLM timeout hoặc
bằng chứng rate limit. Không có bằng chứng cần sửa code timeout của sandbox.

[Expected/actual gốc](original-ci/MCP_SPEC_007/result.json),
[native events](original-ci/MCP_SPEC_007/events.jsonl), [nguồn/hash](original-ci/provenance.json).

## Đã sửa phần truyền nhiệm vụ

`run_tests.render_task()` bổ sung các command input trong khối bash nguyên văn,
để agent không phải giải mã chuỗi JSON chứa shell/Python quotes. Chỉ bổ sung đầu
vào command, không gửi response oracle, không ép kế hoạch cho goal acceptance.
Lưu `<case>/task.txt` để người đọc đối chiếu đúng nội dung đã gửi model.

Không sửa tool calls sau khi model đã gửi, không proxy/viết lại command trên đường
tới MCP. Validator tiếp tục yêu cầu command giống hệt, timeout thật và không có file
muộn. [Lệnh sai cũ vẫn FAIL](original-still-fails.json). [Đối chiếu command và hash](command-comparison.json)
xác nhận command trong native recheck giống từng byte với expected của CI gốc.

**Toàn bộ frozen pack giữ nguyên từng byte**, kể cả manifest và expected outputs.
[Bảng hash đối chiếu với CI](frozen-pack-unchanged.json). Không re-freeze để chấp nhận
đầu ra sai. Regression tests kiểm tra raw command, cú pháp parent/child Python,
không lộ response expectations và không thêm kế hoạch vào ba goal.

## Kết quả sau sửa tại local

| Nhóm | Kết quả | Minh chứng |
| :--- | :--- | :--- |
| Native OpenCode + GLM + MCP/Docker, full frozen pack | **7/7 PASS**, exit 0 | [Summary](native-recheck/summary.md), [JSON](native-recheck/report.json) |
| SPEC_007 | Command đúng, timed_out=true; lệnh tiếp theo exit 0, không có file muộn; stop STANDBY | [Result](native-recheck/MCP_SPEC_007/result.json), [task thực tế](native-recheck/MCP_SPEC_007/task.txt) |
| Autotest | **373/373 pytest PASS**, Ruff/build PASS | [Summary](autotest/summary.md), [JUnit](autotest/core/pytest.xml) |
| Cleanup gateway | Không có lỗi | [Cleanup](cleanup.json) |

Đây là kết quả local mới, không thay thế kết luận FAIL của CI cũ. Chưa khẳng định
toàn bộ CI trên main đã xanh; bản sửa được bổ sung trên nhánh pipeline để kiểm tra.

## CI nhánh chứa bản sửa

[Run 49459705342](https://github.com/ntk223/DACN/actions/runs/49459705342), commit
`c088ae8`, nhánh `codex/opensandbox-testing-pipeline`: **SUCCESS**.
Autotest, Integration, MCP regression không LLM và System quality gate đều SUCCESS.
Hai job OpenCode/spec-agent SKIPPED đúng điều kiện nhánh; không coi là agent PASS.
[Metadata run/jobs/artifacts](ci-branch/status.json).

Kiểm chứng trực tiếp renderer với agent là lượt native local 7/7 ở trên. Nhánh chưa
merge main. Commit tiếp theo chỉ cập nhật tài liệu/minh chứng với `[skip ci]`.
