# Báo cáo mở rộng kiểm thử agent MCP ưu tiên cao

Ngày 10/12/2026. Đã bổ sung **7 kịch bản** cho 5 nhóm ưu tiên cao và chạy toàn bộ
bộ kiểm thử bằng **OpenCode 2.4.5**, model **zai-org/GLM-5.3-Flash** qua Viettel Gateway,
kết nối native MCP tới gateway Docker riêng.

## Kết quả xác nhận

**CI mới đã SUCCESS cả 3 job** trên commit `9b2ee41`, gồm quality gate của bộ
15 kịch bản. [Mở run 48504878556](https://github.com/ntk223/DACN/actions/runs/48504878556).

| Nhóm | Kết quả | Minh chứng |
| :--- | :--- | :--- |
| GitHub CI: run 48504878556 | **3/3 job SUCCESS**, bộ 15 ca qua quality gate | [Metadata và trạng thái từng bước](../system-testing-2026-12-10/github-ci.json) |
| Local: lượt đầy đủ đầu tiên 15 ca | **13 PASS, 1 FAIL, 1 auth SKIPPED**, exit 1 | [Summary](native/summary.md), [JSON](native/report.json), [JUnit](native/junit.xml) |
| Local: chạy lại ca đã chỉnh prompt | **MCP_AUTO_005 PASS**, exit 0 | [Summary](recheck/summary.md), [JSON](recheck/report.json), [JUnit](recheck/junit.xml) |
| Local: kết quả mới nhất theo từng ca | **14 ca bắt buộc đã có PASS**, 1 auth SKIPPED, tổng hợp hai lượt | Không phải một lượt full-suite exit 0 |
| 7 ca ưu tiên cao mới | **7/7 có kết quả PASS mới nhất**, gồm ca 005 chạy lại sau chỉnh prompt | Bảng kịch bản bên dưới |
| Hồi quy backend | **284/284 pytest PASS**, 0 fail/error/skip | [Summary](backend/summary.md), [JUnit](backend/core/pytest.xml) |
| Runner/pipeline/agent | **77/77 PASS**, là tập con của 284 | [JUnit](unit/pytest.xml) |
| MCP SDK preflight | **7/7 PASS**, kiểm tra hợp đồng trước khi chạy LLM | [JSON](sdk-preflight.json) |

Lượt OpenCode đầy đủ: **1149.436 giây**, 116 native tool events và
129 logical model steps. Lượt kiểm tra lại ca 005: **47.428 giây**.
Event/step, SDK preflight và lượt chạy lặp không được cộng
thành testcase mới. Ca auth chưa bật không được tính coverage xác thực.

## Kịch bản đã bổ sung

Số tool events và thời gian dưới đây lấy từ **local**, gồm lượt chạy lại ca 005;
không phải số đếm lấy từ artifact CI. CI mới xác nhận quality gate của cả bộ mở rộng.

| Mã | Kiểm chứng | Kết quả | Tool events | Giây |
| :--- | :--- | :--- | ---: | ---: |
| MCP_AUTO_005 | Pause/resume, command khi PAUSED bị chặn, renew đúng +120 giây | PASS | 15 | 47.276 |
| MCP_AUTO_006 | Command exit 7 giữ stderr, command sau vẫn thành công | PASS | 6 | 41.803 |
| MCP_AUTO_007 | Timeout kill process con, không có file ghi muộn, phục hồi command | PASS | 6 | 56.225 |
| MCP_AUTO_008 | Tạo/sửa/xóa sau start, pending 2 put/1 delete, auto push/pull, đọc sau stop | PASS | 17 | 141.82 |
| MCP_AUTO_009 | Hai workspace cùng tên file, nội dung riêng, không đọc được output của nhau | PASS | 19 | 139.038 |
| MCP_AUTO_010 | sandbox_wins báo conflict và nhận bản sandbox về VFS | PASS | 11 | 101.258 |
| MCP_AUTO_011 | error chặn pull/command/stop, giữ dữ liệu, giải quyết và stop an toàn | PASS | 16 | 114.296 |

Mỗi ca có expected/actual assertions và log riêng, ví dụ
[MCP_AUTO_005 sau chỉnh prompt](recheck/MCP_AUTO_005/result.json),
[MCP_AUTO_009](native/MCP_AUTO_009/result.json),
[MCP_AUTO_011](native/MCP_AUTO_011/result.json).

## Những thay đổi đã triển khai

- Kịch bản JSON mới trong `mcp-testing/scenarios/automation.json`, đều required.
- Matcher `$datetime_delta` đối chiếu expiry từ tool event, yêu cầu tăng đúng 120 giây,
  có timezone. Timestamp không đổi hoặc lời agent tự báo gia hạn không đủ để PASS.
- Prompt cho phép đúng số workspace mà scenario yêu cầu, tiếp tục sau lỗi dự kiến,
  và thực hiện tuần tự các bước để kiểm tra đúng session/tool order.
- Conflict chỉ dùng hai policy hiện được hệ thống hỗ trợ: `sandbox_wins` và `error`.
  Với `error`, kiểm tra command bị chặn không tạo `blocked.txt` trước khi giải quyết.
- Timeout có process con dự định ghi file sau 4 giây. Sau timeout 1 giây, chờ 5 giây
  và xác nhận không có file ghi muộn, rồi kiểm tra sandbox tiếp tục thực thi.
- CI dùng tối đa 30 model steps/case, job 40 phút, bước scenarios 30 phút để còn thời
  gian cleanup/artifact. Không thêm tự retry để che lỗi.
- Cập nhật README, danh mục AT/IT/AG, báo cáo hệ thống và slide HTML.

## Phạm vi và trạng thái CI

Lượt CI [48504878556](https://github.com/ntk223/DACN/actions/runs/48504878556)
chạy từ commit `9b2ee41` trên `main`, hoàn tất **15:51:12 ngày 10/12/2026 (UTC+7)**.
Tổng thời gian **23 phút 04 giây**:

| Job | Kết quả | Thời gian |
| :--- | :--- | :--- |
| Autotest | SUCCESS | 48 giây |
| Integration test | SUCCESS | 57 giây |
| OpenCode MCP testing | SUCCESS | 21 phút 09 giây |

Bước `Health check and OpenCode MCP scenarios`, cleanup, publish summary và upload
artifact đều **SUCCESS**. Đây là lượt CI cho **bộ 15 ca mới**; 14 ca được cấu hình
bắt buộc, 1 ca auth có điều kiện. Không còn dùng kết quả bộ 8 ca cũ để đại diện bộ mở rộng.

Artifact agent: **`opencode-mcp-48504878556-1`**, lưu đến ngày 24/12/2026.
[Metadata CI](../system-testing-2026-12-10/github-ci.json) ghi trạng thái job/bước và
metadata ba artifact. Chưa tải ZIP CI nên chưa công bố số PASS/SKIP, thời gian từng
ca hay tool events của lượt CI. Các số chi tiết local bên trên giữ nguyên nguồn.

![GitHub Actions: ba job thành công cho bộ kịch bản mở rộng](../system-testing-2026-12-10/screenshots/10-ci-expanded-success.jpg)

Cô lập hai workspace xác nhận đúng ID/nội dung và không lẫn file, chưa phải test
đồng thời hoặc kiểm chứng sandbox escape. Chưa bổ sung auth/RBAC, mass-delete có
token, agent tiếp tục sau restart gateway, upload đúng 50 MB, UI hoặc UAT.

Gateway dùng database/cổng riêng. [Cleanup](cleanup.json) và
[audit Docker/PID](cleanup-audit.json) xác nhận chỉ dọn tài nguyên test được sở hữu.
Tài nguyên và dữ liệu của gateway đang dùng không thuộc phạm vi dọn.

## Lỗi đã phát hiện và cách xác nhận lại

Ca MCP_AUTO_005 lần đầu FAIL vì agent suy ra STANDBY từ output của sandbox_stop,
bỏ qua lời gọi sandbox_status riêng. Pause/resume, expiry +120 giây và dữ liệu đều
đúng, nhưng thiếu tool event nên gate giữ FAIL. [Assertions trước sửa](native/MCP_AUTO_005/result.json).

Đã làm rõ prompt bằng các bước có đánh số và yêu cầu gọi sandbox_status riêng sau
stop, giữ nguyên expected calls và assertions. Chỉ chạy lại ca bị ảnh hưởng sau
chỉnh sửa; không tự retry trong runner. Ca này sau sửa PASS đủ 15 tool events.
Hai lượt local và snapshot kịch bản đều được giữ, mã thoát FAIL ban đầu không bị
ghi đè. Sau đó đã push và chạy toàn bộ bộ mở rộng trên GitHub ở commit `9b2ee41`;
quality gate CI đạt SUCCESS như mục trên.
