# Báo cáo kiểm thử hệ thống Sandbox Kit Clone

Ngày 10/12/2026. Phạm vi: backend, MCP, Docker sandbox và ứng dụng chạy trong
sandbox. Pipeline gồm **Autotest → Integration test → OpenCode MCP testing**.
Kiểm thử giao diện chưa nằm trong phạm vi hiện tại.

**Kết quả CI mới nhất: 3/3 job SUCCESS**, run
[48504878556](https://github.com/ntk223/DACN/actions/runs/48504878556), commit
`9b2ee41`, bộ agent đã mở rộng lên 15 kịch bản. Hoàn tất lúc **15:51:12 ngày
10/12/2026 (UTC+7)**, tổng thời gian **23 phút 04 giây**.

## 1. Công việc đã triển khai

- Tách workflow thành ba job để theo dõi lỗi theo từng tầng.
- Tự động dựng gateway, database và sandbox riêng cho mỗi lượt kiểm thử.
- Tích hợp OpenCode với Viettel AI Gateway, model `zai-org/GLM-5.3-Flash`;
  agent nhận kịch bản và gọi trực tiếp các tool MCP của hệ thống.
- Xây dựng bộ đối chiếu tên tool, tham số, thứ tự gọi, dữ liệu trả về và mã lỗi.
  Kết luận PASS dựa trên sự kiện thực tế, không dựa vào lời agent tự báo.
- Xuất Markdown, JSON, JUnit XML và nhật ký tool; dọn tài nguyên test sau khi chạy.
- Mở rộng bộ agent lên **15 ca**, gồm 7 ca mới cho vòng đời, lỗi lệnh/timeout,
  đồng bộ, cô lập workspace và conflict.
- Bổ sung bộ **spec-based 7 ca riêng**: designer chỉ nhận yêu cầu/hợp đồng; compiler
  tính expected, đóng băng trước chạy. Kiểm chứng trên **3 backend mutants thật**.
- Thiết lập quality gate: mã thoát `0` là đạt, `1` là kiểm thử không đạt,
  `2` là lỗi cấu hình hoặc hạ tầng đối với runner OpenCode.

## 2. Autotest kiểm thử những gì

Nhóm này kiểm tra logic backend tự động, sử dụng FakeProvider ở các ca vòng đời
để kiểm tra nhiều tình huống mà không cần khởi động container thật.

| Nhóm chức năng | Các tình huống được kiểm tra |
| :--- | :--- |
| Database và journal | Khởi tạo nhiều lần; ràng buộc dữ liệu; request trùng không tạo thao tác lặp. |
| VFS và file | Ghi/đọc/sửa/xóa; nội dung và hash; revision, lịch sử; chuẩn hóa đường dẫn; chặn thoát workspace. |
| Upload và quota | Upload nhiều chunk; thiếu chunk; hash sai; download; vượt quota không làm hỏng dữ liệu cũ. |
| MCP và thực thi lệnh | Hợp đồng tool/HTTP; kết quả gRPC; stdout, exit code và timeout. |
| Đồng bộ | Tự đẩy file trước command; nhận kết quả về VFS; xung đột và các cửa sổ crash. |
| Vòng đời và phục hồi | Start/stop, gia hạn, TTL, PAUSED, phiên đang bận; khôi phục metadata; dọn orphan/volume đúng phạm vi. |
| Chính sách và quản trị | Chặn lệnh; xác nhận xóa hàng loạt; REST backend quản trị và worker lifecycle. |
| Tính đúng bộ kiểm thử | Chặn báo xanh khi thiếu test, skip bắt buộc, thiếu bằng chứng hoặc agent tự nhận PASS; kiểm tra parser, che key và cleanup. |

**Kết quả local mới nhất ngày 10/12: 314/314 pytest PASS**, không fail/error/skip;
9 test Docker không được chọn trong lượt backend này. Lượt kiểm tra tập trung
runner/spec/agent đạt **91/91 PASS**, là tập con của 314.
[JUnit backend](../spec-based-2026-12-10/backend/pytest.xml) ·
[JUnit 91 test](../spec-based-2026-12-10/unit/pytest.xml).
Lượt 284 test trước khi bổ sung spec-based vẫn được lưu trong báo cáo lịch sử.

## 3. Integration test kiểm thử những gì

Nhóm này dùng gateway và Docker thật để xác nhận các thành phần phối hợp được
với nhau, đồng thời chạy thử ứng dụng trong sandbox.

| Kịch bản | Kết quả cần xác nhận |
| :--- | :--- |
| MCP HTTP E2E | Tạo workspace, thao tác file, chạy chương trình và nhận kết quả xuyên suốt. |
| Docker và vòng đời | Dữ liệu được đưa vào container; trạng thái sandbox chuyển đúng. |
| Command và timeout | Lệnh chạy trong container; output, exit code và timeout đúng. |
| Tự đồng bộ | File mới/sửa/xóa được đẩy trước command. |
| Dọn orphan | Dọn tài nguyên Docker thuộc phạm vi test theo yêu cầu. |
| Restart Manager | Nhận lại sandbox Docker và thông tin expiry sau restart. |
| SIGKILL giữa command | Kiểm tra phục hồi, bảo toàn dữ liệu và tránh replay command. |
| Chuẩn bị workspace | Loại bỏ file rác của lượt thực thi trước. |
| Image không tồn tại | Trả lỗi rõ ràng thay vì báo thành công. |
| API Express | 22 test HTTP: health, CRUD công việc, validation, JSON lỗi, body quá lớn và 404. |
| API Python | 88 kịch bản: health, validation, CRUD sản phẩm, tìm kiếm/phân trang, đơn hàng, đồng thời và dữ liệu sau restart. |

**Số liệu chi tiết từ các lượt đã lưu ngày 09/12:** Docker **9/9 pytest PASS**;
Express **22/22 PASS**; Python API **88/88 PASS**, ghi nhận **275 HTTP request**.
Các API demo là workload dùng kiểm chứng khả năng chạy ứng dụng của sandbox.
[JUnit Docker](../pipeline-2026-12-09/run-3/integration/pytest.xml) ·
[Báo cáo Express](../express-api-2026-12-09/report.md) ·
[Báo cáo Python API](../python-api-2026-12-09/report.md).

## 4. Agent OpenCode kiểm thử những gì

Agent dùng native MCP client của OpenCode. Bộ xác minh đối chiếu tên tool, tham số,
thứ tự gọi và output thực tế với các kịch bản JSON cố định. **CI mới đã qua quality
gate cho bộ 15 ca**. Bảng dưới giữ số liệu **local**, tổng hợp lượt đầy đủ và lượt
kiểm tra lại ca 005 sau chỉnh prompt; chưa đối chiếu từng ca trong artifact CI.

| Mã | Kịch bản | Kết quả local mới nhất |
| :--- | :--- | :--- |
| MCP_INT_001 | Kết nối MCP, tạo workspace và kiểm tra STANDBY | PASS |
| MCP_INT_002 | Session không tồn tại trả session_not_found | PASS |
| MCP_INT_003 | MCP thiếu xác thực phải trả 401/403 khi auth bật | SKIPPED |
| MCP_AUTO_001 | Ghi, đọc, sửa và đọc lại file VFS | PASS |
| MCP_AUTO_002 | conflict_policy sai trả invalid_request | PASS |
| MCP_AUTO_003 | Path traversal trả invalid_path | PASS |
| MCP_AUTO_004 | Thiếu path bị native OpenCode validation chặn | PASS |
| MCP_AUTO_005 | Pause/resume, command khi PAUSED bị chặn, renew đúng +120 giây | PASS sau chỉnh prompt |
| MCP_AUTO_006 | Command exit 7 giữ stderr, command sau vẫn thành công | PASS |
| MCP_AUTO_007 | Timeout kill process con, không có file ghi muộn, phục hồi command | PASS |
| MCP_AUTO_008 | Tạo/sửa/xóa sau start, pending 2 put/1 delete, auto push/pull, đọc sau stop | PASS |
| MCP_AUTO_009 | Hai workspace cùng tên file, nội dung riêng, không đọc được output của nhau | PASS |
| MCP_AUTO_010 | sandbox_wins báo conflict và nhận bản sandbox về VFS | PASS |
| MCP_AUTO_011 | error chặn pull/command/stop, giữ dữ liệu, giải quyết và stop an toàn | PASS |
| MCP_ACC_001 | Python ra 55, sửa ra 110, pull/stop và đọc lại | PASS |

**Lượt đầy đủ: 13 PASS, 1 FAIL, 1 auth SKIPPED, exit 1, 1149.436 giây.**
Ca 005 FAIL do agent thiếu lời gọi status sau stop; đã làm rõ prompt và chạy lại
riêng ca này: **PASS, exit 0**. Kết quả mới nhất có **14 ca bắt buộc đã PASS và 1 auth
SKIPPED qua hai lượt local**. Sau đó bộ mở rộng được push và quality gate của
lượt CI mới đã đạt; không ghi đè lịch sử FAIL của lượt local đầu tiên.
Ca auth chưa bật không tính coverage. Ca thiếu path xác nhận validation tại OpenCode.

[Báo cáo 7 ca ưu tiên cao](../mcp-priority-2026-12-10/report.md) ·
[Kết quả từng ca](../mcp-priority-2026-12-10/native/summary.md) ·
[JSON lượt đầy đủ](../mcp-priority-2026-12-10/native/report.json) ·
[Kiểm tra lại ca 005](../mcp-priority-2026-12-10/recheck/summary.md).

Luồng E2E tiêu biểu: tạo workspace và mã Python, chạy ra **55**, sửa hệ số thành 2,
tự push và chạy ra **110**, pull rồi stop. Sau stop vẫn đọc được kết quả **110** trong VFS.

### 4.1. Bộ kiểm thử độc lập từ đặc tả

Đã triển khai thêm bộ 7 ca riêng: file rỗng, Unicode, cô lập workspace, từ chối
đường dẫn vượt thư mục mà không làm hỏng dữ liệu, tính tuyến tính khi đổi hệ số,
exit/stderr và timeout có process con. **Local: 7/7 PASS**, exit 0, **176.692 giây**.

Agent thiết kế không có tool/MCP, chỉ nhận bản yêu cầu và hợp đồng; không nhận
source, test cũ hay output của hệ thống. Compiler tính expected từ input/bất biến,
lưu hash trước chạy. Bộ này không tự sửa expected để khớp kết quả chạy.

Chạy lại ba ca trên gateway riêng có lỗi lưu trữ thật: mất Unicode, biến file rỗng
thành newline và lẫn workspace. **3/3 lỗi bị phát hiện (KILLED)**. Các lượt mutant
FAIL đúng chủ đích ở assertion output MCP, nên campaign kiểm chứng đạt PASS.

Baseline yêu cầu vẫn cần người nghiệm thu rà soát; agent hiện sinh input/biến thể
trong sáu nhóm tính chất đã định nghĩa. Đây chưa phải chứng nhận độc lập toàn hệ thống.
Workflow manual mới đã có, **chưa chạy trên GitHub**.

[Báo cáo spec-based và bằng chứng](../spec-based-2026-12-10/report.md) ·
[Cách chạy](../../testing/spec-based-testing.md).

## 5. Kết quả GitHub Actions mới nhất

[Run 48504878556](https://github.com/ntk223/DACN/actions/runs/48504878556),
commit `9b2ee41` trên `main`, kích hoạt bằng push: **SUCCESS**.
Hoàn tất **15:51:12 ngày 10/12/2026 (UTC+7)**; tổng thời gian **23 phút 04 giây**.

| Job | Kết quả | Thời gian |
| :--- | :--- | :--- |
| Autotest | SUCCESS | 48 giây |
| Integration test | SUCCESS | 57 giây |
| OpenCode MCP testing | SUCCESS | 21 phút 09 giây |

**Bộ CI mới gồm 15 kịch bản MCP**, trong đó 14 ca bắt buộc và 1 ca xác thực có điều
kiện. Bước chạy OpenCode/scenarios đã SUCCESS; cleanup, xuất summary và upload
artifact cũng SUCCESS. Bộ mở rộng đã được kiểm tra trọn luồng CI trên GitHub.

Ba artifact được lưu tới ngày **24/12/2026** tại run trên:

- `autotest-48504878556-1`: kết quả Autotest.
- `integration-test-48504878556-1`: kết quả Integration.
- `opencode-mcp-48504878556-1`: báo cáo agent, kết quả từng ca, log tool và cleanup.

![CI mới: Autotest, Integration và OpenCode đều thành công](screenshots/10-ci-expanded-success.jpg)

[github-ci.json](github-ci.json) lưu commit, trạng thái từng job/bước, thời gian và
metadata artifact từ GitHub API. Chưa tải ZIP artifact CI nên chưa công bố số
PASS/SKIP hay số tool events của riêng lượt CI; số đếm chi tiết ở các mục trước
vẫn dẫn về những lượt local tương ứng. Kết quả CI cũ cho bộ 8 ca được giữ tại
[github-ci-48470086606.json](github-ci-48470086606.json) để truy vết.

Run CI này có trước phần spec-based; không dùng nó để khẳng định workflow mới
hoặc bộ 7 ca/3 mutants đã chạy trên GitHub.

## 6. Phạm vi còn cần bổ sung

- Xác thực/phân quyền MCP và RBAC: chưa được xác nhận; cần bật cơ chế auth thực tế.
- Chưa đủ bằng chứng cho upload đúng 50 MB, toàn bộ nhánh scheduler dọn orphan
  trên Docker và đối chiếu đầy đủ các case chuẩn giữa hai provider.
- Kiểm thử giao diện, tải/hiệu năng chuyên biệt và UAT có người nghiệm thu chưa thực hiện.

Không cộng test ứng dụng, số lần gọi tool, nhóm kịch bản hoặc các lượt chạy lặp
vào tổng pytest. Các kết quả trên xác nhận những luồng đã nêu; không đồng nghĩa
toàn bộ yêu cầu hệ thống đã được nghiệm thu.
