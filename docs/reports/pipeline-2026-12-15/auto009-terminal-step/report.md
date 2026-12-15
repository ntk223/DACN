# AUTO_009 — agent gọi thừa tool sau khi hoàn tất

## Nguyên nhân

[CI main 49490839881](https://github.com/ntk223/DACN/actions/runs/49490839881),
commit `bf2c368`, có **16 PASS, 1 FAIL, 1 auth SKIPPED** ở job OpenCode.
Autotest, Integration và MCP không LLM SUCCESS; spec-agent SKIPPED do job agent lỗi,
quality gate FAIL. [Metadata gốc](original-ci-status.json).

Artifact người dùng tải về xác nhận AUTO_009 đã thực hiện đúng **19/19 lời gọi
yêu cầu**: hai workspace riêng, source/output đúng, đọc chéo file trả hai lỗi
`file_not_found` dự kiến, dừng và status cả hai đều STANDBY. Mọi assertion nghiệp
vụ có trong ca này đạt. Sau đó agent gọi thêm lời gọi thứ 20:
`command_run("true")` trên session A đã dừng. Backend từ chối đúng bằng
`invalid_request`, không tự khởi động lại sandbox.

Chỉ assertion **exact tool order and count** FAIL, `error_category=agent`.
Đây là lỗi agent không dừng đúng kế hoạch trong lượt này; không có bằng chứng từ
trace này rằng dữ liệu hai workspace bị lẫn hoặc backend cần sửa xử lý command.
[Result gốc](original-ci/result.json), [events](original-ci/events.jsonl),
[task đã gửi](original-ci/task.txt), [nguồn/hash](original-ci/provenance.json).

## Bản sửa

- Viết rõ AUTO_009 thành 19 mục, mỗi mục một call; status B là lời gọi cuối.
- Task renderer bổ sung số call và terminal tool cho các ca fixed, chỉ chứa thông
  tin điều khiển thực thi, không đưa response oracle vào nhiệm vụ.
- Hướng dẫn agent trả JSON bằng text sau bước cuối, không gọi tool để kết thúc
  hoặc xác nhận báo cáo. Không thêm scripted plan vào goal acceptance.

**Không đổi** expected calls/output, required, timeout, step budget, validator,
mã backend hoặc frozen pack. Không cắt trace ở call 19, không bỏ qua call thừa,
không tự retry ca nghiệp vụ để chuyển FAIL thành PASS.
[Đối chiếu với scenario trong artifact CI](change-proof.json).

## Kiểm chứng sau sửa tại local

| Nhóm | Kết quả | Minh chứng |
| --- | --- | --- |
| AUTO_009 qua MCP Python/Docker thật | **1/1 PASS**, đúng 19 calls | [Report](protocol/report.json) |
| AUTO_009 qua OpenCode + GLM/Viettel + Docker thật | **1/1 PASS**, đúng 19 calls; call cuối status B | [Summary](native/summary.md), [result/events/task](native/MCP_AUTO_009/result.json) |
| Autotest | **429/429 pytest PASS**, Ruff và frontend build PASS | [Summary](autotest/summary.json), [JUnit](autotest/pytest.xml) |
| Regression runner/goal/spec focused | **125/125 PASS**, tập con Autotest | [Test nguồn](../../../../tests/test_mcp_testing.py) |
| Cleanup gateway riêng | **PASS**, không lỗi | [Cleanup](cleanup.json) |

Unit regression dùng dữ liệu CI gốc xác nhận **20 calls vẫn FAIL** và 19 calls
yêu cầu có arguments/output hợp lệ; đây là đối chiếu offline, không thay đổi
result FAIL gốc. Ngoài ra kiểm tra footer không lộ expected output và không áp
scripted plan lên goals.

Một lượt native PASS chưa chứng minh agent hết khả năng gọi thừa trong mọi lần.
Kết quả trên chỉ là recheck AUTO_009, không phải chạy lại đủ 18 ca agent hoặc
toàn bộ CI main. Lượt CI gốc vẫn FAIL; cần lượt CI mới sau khi bản sửa vào main.
