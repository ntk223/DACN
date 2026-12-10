# Ma trận yêu cầu và kịch bản backend/MCP

Danh mục chi tiết: [test-scenarios.md](test-scenarios.md). Nguồn có cấu trúc:
[test-scenarios.json](test-scenarios.json). Phạm vi không có kiểm thử giao diện.

| Tiêu chí | Kịch bản hiện có | Mức kiểm chứng / phần còn thiếu |
| :--- | :--- | :--- |
| A1: ứng dụng chạy qua MCP, kết quả về VFS | AT-05…AT-07; IT-01…IT-04; IT-10/IT-11; AG-01 | IT là SDK/Docker xác định; AG-01 dùng AI agent thật ở lượt riêng |
| A2: xung đột và đồng bộ | AT-07/AT-08; IT-04 | Có test hai policy và cửa sổ crash; chưa hoàn tất ánh xạ mọi case chuẩn thành đối chiếu hai provider |
| A3: phục hồi sau sự cố | AT-10; IT-06/IT-07 | FakeProvider + restart/SIGKILL Manager thật trên Docker; AG-05 còn kế hoạch; chưa mô phỏng mất host/volume |
| A4: chặn lệnh và mass-delete | AT-14 | Kiểm tra policy, token, ngưỡng và bảo toàn VFS qua MCP/REST; AG-02/AG-03 chưa có runner riêng; không cần UI |
| A5: upload file 50 MB | AT-04 bao phủ upload/blob/quota | Hiện có 33 MiB và upload chunk; còn thiếu đúng tiêu chí 50 MB dùng được trong Docker |
| A6: TTL và orphan | AT-11/AT-12/AT-13; IT-02/IT-05 | Nhánh chính sách qua FakeProvider; IT-05 dọn Docker theo yêu cầu; scheduler theo tuổi trên Docker chưa đủ mọi nhánh |
| A7: case chuẩn trên hai provider | AT-09…AT-13; IT-02…IT-09 | Có hai nhóm test nhưng không tương ứng một-một; chưa tuyên bố đủ ma trận 9 case chuẩn |
| Workload Express | IT-10 | 22 HTTP test ứng dụng trong sandbox; không cộng vào pytest nền tảng |
| Workload Python | IT-11 | 88 kịch bản/275 request ở lượt chuẩn; concurrency và restart tiến trình API; không phải benchmark |
| Tính đúng pipeline | AT-16 | Test report rỗng/skip/thiếu/trùng, false PASS, exit lỗi; ba job, audit relay và agent outcome |
| CI hosted | Hai job Autotest → Integration test | [Run 48352619115](https://github.com/ntk223/DACN/actions/runs/48352619115) đã SUCCESS ở commit 6a854f8; không phải xác nhận UAT/agent CI |
| CI agent mới | Job Agent E2E sau Integration trên main, hoặc chạy thủ công | GitHub-hosted + OpenCode mcp-tester; cần LLM_API_KEY hoặc VIETTEL_API_KEY; chưa có bằng chứng GitHub run mới PASS |

## Số liệu tham chiếu và cách đếm

- Job Autotest: **223 pytest**, không thu thập `test_admin_ui.py`.
- Job Integration test: **9 pytest Docker**, cộng riêng **22 test Express** và **88 test Python API**.
- Tổng pytest nền tảng: **232**. 16 nhóm AT và 11 nhóm IT không được cộng thành test case mới.
- AG-01: một luồng agent với **12 điều kiện verifier**. AG-02…AG-05 là kế hoạch,
  không có kết quả thực thi riêng và không được tính PASS.
- Số liệu là mốc đã kiểm chứng trước khi sinh lại danh mục, không phải một lần chạy mới.

## Gate bắt buộc

[required-tests.json](required-tests.json) được sinh từ các `test_refs` có `required=true`
trong catalog. Generator kiểm tra tên hàm tồn tại và đúng nhóm Autotest/Docker.
JUnit checker báo không đạt nếu thiếu test đại diện; các case tham số vẫn chạy đầy đủ
theo pytest. Không tự biến kịch bản `planned` thành một test đã đạt.

Đổi tên/xóa test thì cập nhật catalog rồi sinh lại tài liệu/gate. Những yêu cầu còn thiếu
giữ trạng thái chưa đủ bằng chứng, kể cả khi hai job CI đều xanh.
