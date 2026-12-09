# Kế hoạch xây dựng pipeline kiểm thử Sandbox Kit Clone

Ngày lập: **09/12/2026**. Trạng thái: **kế hoạch triển khai**, chưa phải workflow CI đã chạy.
Ước lượng: **5 ngày làm việc cho một người**; phụ thuộc khả năng sử dụng runner Docker
và tài khoản agent. Ưu tiên có pipeline xác định chạy ổn định trước, sau đó tích hợp agent và UAT.

**Cập nhật triển khai 09/12:** pipeline local v1 và các file workflow đã được xây dựng;
xem [hướng dẫn chạy hiện hành](../testing/README.md). Kế hoạch bên dưới được giữ làm
mốc đối chiếu; UAT và lần chạy workflow trên GitHub cần được xác nhận riêng.

## 1. Mục tiêu và phạm vi

Mỗi thay đổi mã nguồn có thể được kiểm tra tự động trên môi trường sạch, tạo báo cáo
theo kịch bản và lưu bằng chứng. Pipeline kiểm thử **nền tảng sandbox**: VFS, MCP,
Manager, Docker provider, gRPC execution, đồng bộ, phục hồi và an toàn dữ liệu.

Ứng dụng Python/Express là workload mẫu để chứng minh nền tảng chạy được chương trình thật.
Kết quả test ứng dụng được báo riêng với kết quả test nền tảng.
UAT dùng checklist và minh chứng để người nghiệm thu xác nhận yêu cầu sử dụng.
Trong đợt này không triển khai production, Kubernetes, load test hoặc xây framework multi-agent.

## 2. Hiện trạng có thể tái sử dụng

| Thành phần | Hiện có | Cần bổ sung |
| :--- | :--- | :--- |
| Pytest nền tảng | Lần kiểm chứng 07/12: 221 passed, có test Docker và MCP HTTP thật | Phân nhóm test, dependency tái lập, chế độ CI nghiêm ngặt |
| E2E MCP SDK | `scripts/demo_e2e.py --driver sdk`, 12 điều kiện | Chuẩn hóa artifact và đưa vào job integration; tránh chạy trùng test đã bao phủ |
| E2E agent | `scripts/demo_e2e.py --driver codex`, log tool call và kiểm chứng độc lập | Preflight agent, job riêng, phân biệt lỗi agent/hệ thống/môi trường |
| Workload Express | `examples/express-api`, 22 HTTP test đạt ngày 09/12 | Tự quản lý gateway, runtime Node và thu kết quả trong pipeline |
| Báo cáo | Markdown, JSON, JUnit, log tool MCP, ảnh minh chứng thủ công | Bộ tổng hợp báo cáo chung gắn commit và run ID |
| CI | Chưa có workflow trong repository | Workflow và hướng dẫn chạy local tương đương |

Các con số trên là kết quả lịch sử; pipeline mới phải chạy lại và ghi số thực tế.

## 3. Thiết kế luồng kiểm thử

```text
Pull request / push / chạy thủ công
       │
       ├── quality: lint Python + kiểm tra/build frontend
       └── core: test logic và FakeProvider
                    │
         cả hai đạt ▼
       integration: build image → MCP HTTP + Docker/gRPC + recovery
                    │
                    └── workload: chạy Express và kiểm tra báo cáo ứng dụng

Chạy thủ công / trước demo / lịch được cấu hình khi triển khai
       └── agent-e2e: kiểm tra điều kiện sẵn sàng → agent gọi MCP → verifier

Mọi nhánh ──→ thu artifact kể cả khi lỗi → báo cáo tổng hợp
                    │
             chọn bản mã đã đạt
                    ▼
           UAT: demo theo checklist → người nghiệm thu xác nhận
```

Nhóm test nền tảng xác định là kiểm tra bắt buộc trên PR. Job agent cần tài khoản
và có độ trễ biến động, chạy riêng khi yêu cầu và bắt buộc cho bản bàn giao có tuyên bố
agent E2E. Không bắt các PR chỉ sửa tài liệu phải tiêu thụ lượt agent.
GitHub Actions là nơi chạy CI theo repository GitHub hiện có; lệnh local giữ cùng hành vi.

## 4. Các đầu việc triển khai

| Mã | Đầu việc | Sản phẩm bàn giao | Điều kiện hoàn thành |
| :--- | :--- | :--- | :--- |
| P1 | Chuẩn hóa dependency Python, dependency test/Docker/gRPC, Node và lockfile | Cài đặt tái lập từ repo sạch | Máy sạch cài và import đầy đủ, không dựa vào package cài sẵn trên máy phát triển |
| P2 | Phân loại test, lập danh sách kịch bản bắt buộc | Marker `unit`, `integration`, `e2e`, giữ `docker`; bảng ánh xạ test → yêu cầu | Mỗi nhóm chạy riêng được; không gọi toàn bộ `not docker` là unit |
| P3 | Viết runner local điều phối test | `make verify`, preflight, khởi động/chờ/tắt gateway, thư mục artifact | Một lệnh chạy nhóm xác định; exit code phản ánh đúng kết quả |
| P4 | Hoàn thiện integration Docker | Build image và chạy MCP HTTP, exec, sync, recovery trong môi trường riêng | Thiếu Docker/image hoặc bỏ qua kịch bản bắt buộc làm job thất bại |
| P5 | Đưa workload Express vào pipeline | Runtime Node tái lập, `npm ci`, báo cáo HTTP | 22 test hiện có chạy trong Docker; báo cáo về VFS, còn sau stop |
| P6 | Tích hợp agent E2E | Job agent, prompt, tool log, verifier, timeout | Agent gọi MCP thật; verifier đối chiếu kết quả; không lấy lời agent làm PASS |
| P7 | Tự động sinh báo cáo và CI | Workflow GitHub Actions, Markdown/JSON/JUnit, artifact | Báo cáo kể cả khi test lỗi; workflow không xanh khi job bắt buộc lỗi |
| P8 | Soạn UAT và diễn tập bàn giao | Checklist, phiếu kết quả, hướng dẫn demo | Người nghiệm thu có thể chạy lại các bước và đọc bằng chứng |

Build image và test Docker nên nằm cùng job để dùng đúng image vừa build.
Nếu tách job, phải truyền và nạp lại image, ghi nhận image ID; không giả định Docker daemon
được chia sẻ giữa các job. Node có thể nằm trong image test riêng; giữ provider nhận image cấu hình
và bổ sung cấu hình cho các test hiện còn dùng tên image mặc định cố định.

## 5. Kịch bản bắt buộc và mức kiểm chứng

| Mã | Kịch bản | Mức kiểm chứng yêu cầu |
| :--- | :--- | :--- |
| IT-01 | Ghi/đọc/sửa/xóa file; lịch sử và revision | Pytest VFS, MCP contract |
| IT-02 | MCP ghi mã → Docker thực thi → pull → đọc file | HTTP MCP thật và Docker thật |
| IT-03 | Sửa VFS rồi chạy lại → tự push mã mới | Docker thật; đối chiếu stdout và file |
| IT-04 | Hai phía cùng sửa file, hai conflict policy | Test đồng bộ xác định; E2E đại diện trên Docker |
| IT-05 | Kill server giữa thao tác → restart → nhận lại sandbox | Tiến trình thật, Docker thật; không replay shell |
| IT-06 | TTL nhận file trước khi dọn; PAUSED/busy được bảo vệ | FakeProvider cho biên lỗi, Docker cho luồng thực tế |
| IT-07 | Orphan theo tuổi, không dọn nhầm STARTING/PAUSED | FakeProvider cho nhánh chính sách; bổ sung Docker scheduler theo tuổi còn thiếu |
| IT-08 | Lệnh nguy hiểm và mass-delete/token hết hiệu lực | Kiểm tra mã lỗi, VFS không đổi, lệnh không thực thi |
| IT-09 | Upload file 50 MB, hash và quota | HTTP upload + lưu trữ + dùng file trong Docker; quota kiểm riêng |
| IT-10 | Express CRUD và lỗi đầu vào | 22 HTTP test của ứng dụng chạy trong sandbox |
| IT-11 | Stop an toàn và đọc được kết quả sau stop | Đối chiếu VFS, DB, container và volume trước cleanup dự phòng |
| AE-01 | Agent tự tạo/chạy/sửa chương trình bằng MCP | Agent thật, tool trace, bộ kiểm chứng độc lập |

50 MB là tiêu chí A5 trong kế hoạch PoC; các test blob 33 MiB đã có không thay thế tiêu chí này.
Nhánh mới/chưa kiểm chứng phải ghi rõ, không gộp mọi kết quả FakeProvider thành Docker thật.

## 6. Môi trường và điều kiện đạt

- Mỗi run có mã riêng, database riêng, cổng riêng và danh sách tài nguyên sở hữu.
- Một tiến trình gateway cho mỗi database; không chạy nhiều worker trên cùng dữ liệu test.
- Chỉ dọn tài nguyên của run. Tắt quét orphan toàn daemon khi dùng Docker host chung;
  test orphan dùng môi trường Docker riêng hoặc thực thi tuần tự trên runner chuyên dụng.
- Cleanup luôn chạy; kiểm tra hành vi stop/dọn của hệ thống **trước** cleanup dự phòng.
- Không test nào thuộc danh sách bắt buộc bị skip hoặc không được thu thập.
  Phân biệt deselected do chọn nhóm với skipped. Thiếu điều kiện hạ tầng không được tính PASS.
- Timeout rõ ràng cho khởi động, lệnh sandbox, test và agent. Thất bại giữ log trước khi cleanup.
- Kết quả gồm PASS/FAIL/BLOCKED; BLOCKED vì môi trường làm job bắt buộc không đạt.
- Không tự retry để che lỗi; lượt retry có ID và kết quả riêng.
- Job agent chỉ chạy trên mã tin cậy với tài khoản đã cấu hình đúng cho runner.
  Không sao chép credential cá nhân vào repo hoặc artifact. Chưa có tài khoản thì ghi BLOCKED,
  không chuyển ngầm sang SDK và báo là agent đã chạy.

Trước khi nghiệm thu, chạy pipeline xác định thành công **3 lần trên môi trường sạch**.
Chạy agent E2E **3 lượt độc lập** và báo tỷ lệ đạt; mọi lượt lỗi phải được lưu và đánh giá.

## 7. Báo cáo đầu ra

Mỗi run lưu:

```text
artifacts/<run-id>/
  summary.md, summary.json, metadata.json
  pytest/core.xml, integration.xml
  workload/express-test-results.json, test-output.txt
  agent/prompt.txt, events.jsonl, tool-calls.jsonl
  logs/server.log, setup.log
  uat/checklist.md, evidence/       # khi thực hiện UAT
```

Metadata ghi commit SHA, thời điểm, runtime, provider và image ID. Tool log ghi thứ tự,
thời điểm/thời lượng, tham số, kết quả/lỗi; che credential và header nhạy cảm nếu có.
Thu lỗi transport ngay cả khi chưa có kết quả MCP. Không lấy log tự khai của agent làm bằng chứng duy nhất.
Ảnh chỉ chụp khi có giao diện thực tế, không tái dựng ảnh để thay bằng chứng chạy.

Báo cáo tách: test nền tảng, điều kiện E2E, test ứng dụng và UAT. Không cộng 12 điều kiện
trong một E2E vào số test pytest, không cộng các lượt chạy lặp thành số test khác nhau.
Job tổng hợp giữ nguyên trạng thái lỗi của các job phụ thuộc, không chỉ báo thành công vì upload artifact xong.

## 8. Kế hoạch UAT

| UAT | Yêu cầu nghiệm thu | Bằng chứng |
| :--- | :--- | :--- |
| UAT-01 | Agent viết/chạy ứng dụng, nhận kết quả về kho (A1) | Prompt, tool calls, stdout, nội dung file |
| UAT-02 | Xung đột được xử lý đúng policy (A2) | Hai bản file và kết quả xử lý |
| UAT-03 | Tắt đột ngột rồi phục hồi, không chạy lại lệnh (A3) | Sandbox ID trước/sau, file và journal |
| UAT-04 | Chặn lệnh nguy hiểm và xóa hàng loạt (A4) | Mã lỗi, danh sách xóa, VFS còn nguyên |
| UAT-05 | Upload và dùng file 50 MB (A5) | Kích thước/hash và đọc trong sandbox |
| UAT-06 | TTL/orphan dọn đúng, phiên được bảo vệ (A6) | Trạng thái DB/provider và file đã nhận về |
| UAT-07 | Các hành vi chuẩn đạt trên hai provider (A7) | Ma trận test/provider và báo cáo pipeline |

Phiếu UAT có: bản mã, người thực hiện, điều kiện chuẩn bị, bước thực hiện, kỳ vọng,
kết quả thực tế, liên kết minh chứng và xác nhận người nghiệm thu.
Pipeline có thể tự chạy bước kiểm chứng và chuẩn bị báo cáo; quyết định chấp nhận UAT thuộc người nghiệm thu.
Demo dùng dữ liệu riêng, không thay đổi cấu hình hoặc dữ liệu production.

## 9. Lịch triển khai dự kiến

| Ngày | Đầu việc | Kết quả cuối ngày |
| :--- | :--- | :--- |
| 1 | P1–P2: dependency, phân loại, danh sách bắt buộc | Chạy lại được trên môi trường sạch, xác định khoảng trống test |
| 2 | P3–P4: runner local, Docker/MCP integration, fail-on-skip | `make verify` chạy xuyên suốt; chứng minh thiếu Docker hoặc sai kỳ vọng làm job đỏ |
| 3 | P5 và phần báo cáo P7 | Express tích hợp; JSON/JUnit/Markdown, cleanup và log khi lỗi |
| 4 | P6 và workflow P7 | CI chạy được; agent job có điều kiện sẵn sàng và verifier |
| 5 | P8, chạy lặp, xử lý lỗi và chốt tài liệu | Bộ minh chứng, checklist UAT và demo pipeline |

Nếu thiếu thời gian: chốt pipeline xác định, báo cáo và UAT trước; thêm agent E2E đã có
vào bản bàn giao khi điều kiện tài khoản sẵn sàng. Hoãn mở rộng agent tự viết workload mới.
Không tuyên bố nghiệm thu toàn bộ A1–A7 khi kịch bản tương ứng còn BLOCKED/chưa đạt.

## 10. Bộ file dự kiến sẽ triển khai

- `.github/workflows/test.yml`: quality, core, integration/workload, artifact.
- `.github/workflows/agent-e2e.yml`: chạy agent theo yêu cầu, tách khỏi test xác định.
- `scripts/verify.py`: điều phối local và trạng thái tổng.
- `scripts/test_report.py`: đọc JUnit/JSON, kiểm tra kịch bản bắt buộc và tạo báo cáo.
- Cập nhật `pyproject.toml`, lockfile/dependency test, marker và `Makefile`.
- Cập nhật `scripts/demo_e2e.py`, `scripts/demo_express.py`: cấu hình môi trường và log lỗi.
- `docs/testing/README.md`, `docs/testing/uat-checklist.md`, `docs/testing/test-matrix.md`.

Mốc hoàn thành là một run CI có báo cáo tải được, một lệnh local tương đương, bằng chứng
pipeline phát hiện lỗi có chủ đích trong môi trường test và bộ UAT tái thực hiện được.
