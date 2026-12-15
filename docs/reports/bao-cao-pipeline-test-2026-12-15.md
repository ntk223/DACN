# Báo cáo triển khai pipeline kiểm thử hệ thống Sandbox

**Ngày báo cáo:** 15/12/2026. **Nhánh làm việc:** `codex/demo-monitoring-ui`,
kế thừa nhánh triển khai pipeline. Báo cáo mô tả cấu hình đã có
trong mã nguồn và các lượt chạy có minh chứng; không coi tất cả kết quả là một
lượt CI duy nhất.

## 1. Mục tiêu và phần đã xây dựng

Xây dựng pipeline tự động kiểm tra backend, giao thức MCP và luồng sử dụng sandbox
trên Docker thật. Pipeline phát hiện lỗi, lưu bằng chứng và trả kết quả PASS/FAIL
để người phát triển biết thay đổi có đáp ứng các kiểm tra bắt buộc hay không.

Đã triển khai workflow GitHub Actions, runner kiểm thử local/CI, bộ kịch bản MCP,
OpenCode agent, bộ kiểm chứng kết quả, báo cáo JUnit/JSON và quality gate tổng hợp.
Môi trường test có gateway, DB và tài nguyên riêng; có health check và cleanup.
Phạm vi hiện tại là backend/MCP, chưa có kiểm thử giao diện hay nghiệm thu UAT.

## 2. Luồng pipeline

```mermaid
flowchart TD
    A[Push / Pull Request / Chạy thủ công] --> B[1. Autotest]
    B --> C[2. Integration test]
    C --> D[3. MCP regression không LLM]
    D --> E[4. OpenCode MCP - chỉ main]
    E --> F[5. Spec-agent và mutation - chỉ main]
    B --> G[6. System quality gate - luôn kiểm tra kết quả các job]
    C --> G
    D --> G
    E --> G
    F --> G
```

| Tầng | Kiểm tra gì / triển khai thế nào | Điều kiện đạt |
| --- | --- | --- |
| **Autotest** | Ruff, TypeScript/Vite build và pytest backend; đối chiếu danh sách test bắt buộc | Không failure/error/skip, không thiếu test bắt buộc |
| **Integration** | Build image, chạy Docker/MCP thật; chạy ứng dụng Express và Python API bên trong sandbox | Test tích hợp và workload đều đạt, cleanup thành công |
| **MCP không LLM** | Thư viện MCP Python gọi tool thật: 14 regression và 7 ca đặc tả đã chốt | Response, tham số, dữ liệu và trạng thái khớp expected |
| **OpenCode MCP** | Agent dùng LLM gọi MCP: 15 ca regression/acceptance theo kịch bản và 3 ca theo mục tiêu | 17 ca bắt buộc đạt khi auth chưa bật; ca auth có điều kiện được báo riêng |
| **Spec-agent + mutation** | Agent chạy 7 ca đặc tả đã đóng băng; kiểm tra khả năng phát hiện 3 lỗi backend cài sẵn trong môi trường riêng | Baseline 7 ca đạt và phát hiện đúng cả 3 lỗi bằng assertion output |
| **Quality gate** | Đối chiếu trạng thái 5 job trước theo nhánh/sự kiện | Job bắt buộc phải SUCCESS; fail/cancelled/missing hoặc skip sai điều kiện làm gate FAIL |

**Nhánh `codex/**` thông thường và PR:** chạy Autotest → Integration → MCP không
LLM → Gate; hai job LLM được SKIPPED theo cấu hình. **`main`:** chạy đầy đủ các
tầng theo thứ tự. Gate dùng `always()` để vẫn đánh giá khi tầng trước thất bại.
Build frontend chỉ kiểm tra biên dịch, không phải kiểm thử hành vi giao diện.

## 3. Những kịch bản chính

| Nhóm kịch bản | Nội dung đã xây dựng |
| --- | --- |
| Kết nối MCP | Initialize, khám phá tool, gọi tool, lỗi session không tồn tại |
| Quản lý file | Tạo/đọc/sửa/liệt kê/xóa; bảo toàn nội dung, Unicode và file rỗng |
| Đầu vào không hợp lệ | Thiếu/sai tham số, từ chối path traversal |
| Vòng đời sandbox | Start, pause/resume giữ dữ liệu, gia hạn, stop và trạng thái sau stop |
| Chạy chương trình | Exit code, stderr, timeout hủy cả nhóm tiến trình; vẫn chạy lệnh tiếp theo được |
| Đồng bộ và xung đột | Auto-push create/edit/delete, pull output; chính sách `sandbox_wins` và `error`, không mất dữ liệu |
| Cách ly workspace | Hai workspace dùng cùng đường dẫn nhưng dữ liệu và kết quả độc lập |
| Acceptance qua agent | Sửa JSON giữ trường khác; tự viết/chạy/sửa chương trình ra **20 → 80**, kết quả còn sau stop; cập nhật A không đổi B |
| Workload ứng dụng | Chạy server Express/Python trong sandbox rồi kiểm tra HTTP API |

Luồng end-to-end đại diện: **tạo workspace → ghi source/input → start sandbox →
chạy chương trình → sửa source → tự đồng bộ → chạy lại → pull/stop → đọc và đối
chiếu kết quả**. Không cần thao tác qua giao diện để kiểm tra luồng backend này.

## 4. Vai trò của agent và cách kết luận kết quả

OpenCode là thành phần thực hiện thao tác qua MCP. Với regression cố định, agent
nhận các bước cần làm; với goal acceptance, agent nhận mục tiêu và tự chọn tool.
Runner lưu tool events thật, rồi validator bên ngoài đối chiếu arguments, output,
ID sở hữu, trạng thái và thứ tự cần thiết. Không dùng lời agent tự báo “PASS” làm
kết luận test. Lỗi provider/timeout agent được phân biệt với assertion MCP sai.

Bộ spec được chuẩn bị từ yêu cầu và hợp đồng MCP rồi version hóa/đóng băng trước
khi chạy. CI xác minh frozen pack, không sinh lại expected theo output hệ thống.
Ba mutant kiểm tra việc phát hiện mất Unicode, thêm newline vào file rỗng và dùng
chung dữ liệu giữa workspace. Đây là bằng chứng phát hiện ba lỗi cụ thể, không
phải bằng chứng bộ test đã bao phủ mọi lỗi hoặc hoàn toàn độc lập với người viết.

## 5. Kết quả đã có minh chứng

Các dòng dưới là **những lượt chạy riêng**, trên các phiên bản khác nhau; không
cộng thành một tổng test và không quy kết quả local thành kết quả CI.

| Phạm vi | Kết quả xác nhận | Nguồn |
| --- | --- | --- |
| Autotest local sau bổ sung UI/API giám sát | **381/381 PASS**, đủ 131 test bắt buộc; Ruff/build PASS | [Summary](../ui/evidence/autotest-summary.json) |
| Backend local sau mở rộng tiếp | **427/427 PASS**, đủ 149 hàm bắt buộc | [Summary mới](pipeline-2026-12-15/coverage-audit/final/summary.json) |
| Docker local sau mở rộng test provider thật | **11/11 PASS**, đủ 11 hàm bắt buộc | [JUnit Docker](pipeline-2026-12-15/coverage-audit/final/docker-pytest.xml) |
| Autotest sau làm rõ điểm kết thúc nhiệm vụ agent | **429/429 PASS**, Ruff/build PASS | [Summary](pipeline-2026-12-15/auto009-terminal-step/autotest/summary.json) |
| Recheck AUTO_009 native OpenCode/GLM và protocol, local | Mỗi driver **1/1 PASS**, đúng 19 calls | [Chẩn đoán và minh chứng](pipeline-2026-12-15/auto009-terminal-step/report.md) |
| Docker/MCP integration local | **9/9 PASS** | [Summary tích hợp](pipeline-2026-12-15/integration/summary.json) |
| Workload Express local | **22/22 PASS** | [Summary tích hợp](pipeline-2026-12-15/integration/summary.json) |
| Workload Python API local | **88/88 PASS**, 275 HTTP requests | [Summary tích hợp](pipeline-2026-12-15/integration/summary.json) |
| MCP Python, không LLM, local | **14/14 regression + 7/7 frozen spec PASS** | [Minh chứng protocol](pipeline-2026-12-15/protocol-regression/report.md) |
| Phát hiện lỗi cài sẵn qua protocol, local | **3/3 DETECTED**, lỗi đúng output assertion | [Minh chứng mutation](pipeline-2026-12-15/protocol-regression/mutants/proof.json) |
| Goal acceptance OpenCode native, local | **3/3 PASS** | [Báo cáo agent](pipeline-2026-12-15/goals/summary.md) |
| Spec-agent OpenCode native sau sửa cách truyền command, local | **7/7 PASS**, giữ nguyên frozen pack | [Báo cáo spec-agent](pipeline-2026-12-15/spec007-command-delivery/report.md) |
| CI nhánh pipeline, commit `c088ae8` | **SUCCESS:** 4 job không LLM/gate đạt, 2 job LLM SKIPPED đúng điều kiện | [Run 49459705342](https://github.com/ntk223/DACN/actions/runs/49459705342), [metadata đã lưu](pipeline-2026-12-15/spec007-command-delivery/ci-branch/status.json) |
| Minh chứng gate âm trên nhánh riêng | Workflow **FAIL đúng chủ đích** vì assertion bắt buộc `MCP_SPEC_002` sai | [Run 49444713005](https://github.com/ntk223/DACN/actions/runs/49444713005), [báo cáo gốc](pipeline-2026-12-15/report.md) |

CI main mới [49490839881](https://github.com/ntk223/DACN/actions/runs/49490839881),
commit `bf2c368`, **FAIL tại AUTO_009 [agent]**: agent làm đúng 19 bước rồi gọi
thừa `command_run("true")` sau stop. Autotest, Integration và MCP không LLM đều
SUCCESS; spec-agent SKIPPED và quality gate FAIL. Đã giữ nguyên expected/validator,
làm rõ điểm kết thúc nhiệm vụ, chạy native local đạt 1/1 với đúng 19 calls.
[Chi tiết và metadata gốc](pipeline-2026-12-15/auto009-terminal-step/report.md).
Các kết quả local không thay thế kết luận FAIL của run CI cũ và chưa xác nhận
toàn bộ CI main sau bản sửa này đã xanh.

## 6. Báo cáo và điều kiện hoàn tất

Mỗi tầng xuất summary/log và artifact GitHub, lưu 14 ngày. Với MCP/agent có thêm
`report.json`, `junit.xml`, `result.json` từng case, tool events/protocol và
`failure-details.json`. Traceability nối yêu cầu → testcase → kết quả → log.
Kết quả SKIPPED/NOT_EXECUTED không được tính là PASS hoặc coverage đã có.

Để hoàn tất minh chứng bản sửa mới: đưa bản sửa qua PR vào `main`, chạy đầy đủ
và lưu kết quả cả hai job agent/spec. Auth rejection
hiện có điều kiện, chưa chứng minh RBAC; UI automation và UAT vẫn ngoài phạm vi.

Mã triển khai chính: [workflow](../../.github/workflows/test.yml),
[runner Autotest/Integration](../../scripts/verify.py),
[runner MCP](../../scripts/mcp_regression.py),
[runner agent](../../mcp-testing/scripts/run_tests.py),
[quality gate](../../scripts/ci_quality_gate.py).
Chi tiết chạy lại: [hướng dẫn pipeline](../testing/pipeline-implementation.md).

## 7. Độ bao phủ và tinh gọn test

Đã mở rộng **sáu file test hiện có**, giữ nguyên mã production và mẫu số coverage
**3.341 dòng thực thi, 800 nhánh**. Chỉ loại trừ protobuf sinh tự động như lúc đo
ban đầu; không loại thêm module để nâng tỷ lệ.

| Phạm vi thực thi | Chỉ số | Bộ cũ | Bộ đã mở rộng |
| --- | --- | --- | --- |
| Core không Docker | Dòng mã | 83,75% | **87,43%** |
| Core không Docker | Nhánh điều kiện | 74,38% | **81,75%** |
| Hợp nhất core + Docker | Dòng mã | 89,91% | **94,19%** |
| Hợp nhất core + Docker | Nhánh điều kiện | 78,50% | **87,25%** |

Hợp nhất là lấy hợp của dòng/nhánh đã chạy từ hai file coverage, không cộng phần
trăm. Mốc core và kết quả hợp nhất là hai phạm vi thực thi khác nhau, không so sánh
chéo để khẳng định mức tăng. So với mốc hợp nhất cũ, kiểm tra thêm **143 dòng và
70 nhánh**. Bộ cũ là lượt 381 core và 9 Docker cũ; bộ mới gồm 427 core và 11 Docker.
Các lượt này đều dùng cùng mã nguồn production.

| Module — coverage hợp nhất | Dòng | Nhánh |
| --- | --- | --- |
| Cấu hình | 100,00% | 100,00% |
| VFS core | 98,34% | 93,33% |
| Lifecycle/recovery | 98,83% | 93,06% |
| Exec client | 97,08% | 88,46% |
| Workspace sync | 94,36% | 90,48% |
| Docker provider | 94,94% | 86,00% |

Các tình huống tăng chất lượng kiểm thử:

- **Dữ liệu bền vững:** SQLite abort thật ở transaction write/import/delete/sync-ack
  phải rollback nội dung, revision, history, tombstone và baseline; retry được.
  File không phải UTF-8, import blob lặp/sai size và pull hỏng không làm mất dữ liệu.
- **Thực thi:** chỉ retry trước output, không replay lệnh đã phát output; stream
  thiếu exit không báo thành công; hủy RPC dừng tiến trình cha/con; pipe đóng sớm
  không vô hiệu timeout. Pull chưa hoàn tất phải chặn stop mất dữ liệu.
- **Recovery/maintenance:** start lỗi dọn staging và giữ source để retry; không
  reset khi ownership/trạng thái chưa rõ; không reaping worker đang chạy, không
  replay shell; cleanup lỗi giữ tài nguyên và cho thử lại.
- **Cấu hình:** env rỗng/sai định dạng, override, cache, mode và ngưỡng không hợp lệ.
- **Docker thật:** pause/start idempotent, start lại stopped, renew hữu hạn/vô hạn,
  metrics paused, diagnostics, giới hạn đọc/liệt kê, file thiếu, network none không
  có endpoint agent và từ chối container thiếu ownership label.

Kết quả: **427/427 core PASS**, **11/11 Docker PASS**, không failure/error/skip.
Ruff PASS. Catalog vẫn **45 nhóm kịch bản**, đối chiếu đủ **149 hàm core và 11 hàm
Docker bắt buộc**. Số hàm không phải tổng testcase vì có tham số hóa. Các lượt
focused là tập con, không cộng thêm. Không phát sinh lượt gọi LLM.

[Summary và hash test](pipeline-2026-12-15/coverage-audit/final/summary.json),
[JUnit core](pipeline-2026-12-15/coverage-audit/final/core-pytest.xml),
[JUnit Docker](pipeline-2026-12-15/coverage-audit/final/docker-pytest.xml),
[coverage hợp nhất trước](pipeline-2026-12-15/coverage-audit/final/combined-before.json),
[coverage hợp nhất sau](pipeline-2026-12-15/coverage-audit/final/combined-after.json),
[audit cleanup](pipeline-2026-12-15/coverage-audit/final/cleanup.json).

**Phạm vi và giới hạn:** kết quả local, không phải CI mới; chưa thu coverage
frontend, runner scripts hoặc tiến trình con gateway/agent trong Docker. Tỷ lệ
PASS không phải code coverage. 9/10 nhóm yêu cầu MCP có ít nhất một ca PASS từ các
report protocol đã lưu; auth vẫn thiếu, không coi là nghiệm thu đầy đủ chín nhóm.

**Đề xuất phân lịch, chưa sửa workflow:** PR giữ backend nhanh, Docker và MCP
không LLM; main thêm 3 goal acceptance bằng agent; nightly/trước demo chạy full
OpenCode, spec-agent, mutation và workload. Nếu áp dụng cần sửa cả điều kiện
quality gate, không chỉ skip job LLM trên main. Coverage CI chưa được cấu hình
thành gate. Ưu tiên giảm lượt LLM trùng lặp thay vì cắt các test backend nhanh.
