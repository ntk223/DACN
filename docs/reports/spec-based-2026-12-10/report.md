# Báo cáo kiểm thử độc lập từ đặc tả

Ngày 10/12/2026. Đã triển khai luồng sinh dữ liệu test bằng OpenCode, tính expected
bằng oracle từ yêu cầu, đóng băng trước khi chạy, thực thi qua native MCP và kiểm
chứng khả năng phát hiện lỗi bằng ba gateway cài lỗi riêng.

## Kết quả thực tế

| Nhóm | Kết quả | Minh chứng |
| :--- | :--- | :--- |
| Thiết kế test bằng OpenCode | Sinh 7 ca, 0 tool calls, không cấu hình MCP | [Generation](generation/generation.json), [native events](generation/events.jsonl) |
| Chạy bộ spec-based trên gateway gốc | **7/7 PASS**, 0 fail/error/skip, exit 0 | [Summary](baseline/summary.md), [JSON](baseline/report.json), [JUnit](baseline/junit.xml) |
| Kiểm tra bằng backend mutants | **3/3 KILLED**, campaign exit 0 | [Summary](mutants/summary.md), [JSON](mutants/report.json), [JUnit](mutants/junit.xml) |
| Hồi quy backend | **314/314 pytest PASS**, 9 Docker tests không được chọn, 0 skip | [JUnit](backend/pytest.xml) |
| Runner/spec/agent regression | **91/91 PASS**, là tập con của 314 | [JUnit](unit/pytest.xml) |
| Cleanup | Không còn tài nguyên test được sở hữu | [Cleanup](cleanup.json), [Docker/PID audit](cleanup-audit.json) |

Không cộng test regression, lượt native agent và lượt chạy trên mutants thành một
con số test duy nhất. Lượt hồi quy bị chặn mở cổng trong môi trường hạn chế đã dừng;
JUnit backend bên trên thuộc lượt chạy lại có quyền mở cổng local, hoàn tất exit 0.

## Khác gì với cách test trước

1. Agent thiết kế chỉ được nhận bản yêu cầu, hợp đồng MCP, schema và seed gợi ý.
   Chạy trong thư mục tạm ngoài repository, state mới, deny toàn bộ tool và không có MCP.
   Không nhận source implementation, bộ test cũ, log hay kết quả chạy hệ thống.
2. OpenCode chỉ đề xuất input và biến thể trong 6 tính chất; không được đặt expected,
   tự viết command tùy ý hay quyết định PASS/FAIL.
3. Compiler suy ra expected từ dữ liệu đầu vào và bất biến đã định nghĩa. Ví dụ
   Unicode đọc lại bằng dữ liệu đã ghi; phép tính tuân theo tổng và hệ số; workspace
   A không được trả dữ liệu của B. Compiler không hỏi hệ thống để lấy đáp án.
4. Lưu frozen pack và SHA-256 trước khi chạy. Kiểm tra hash, baseline và biên dịch
   lại trước/sau chạy; sửa expected rồi cập nhật riêng hash vẫn bị từ chối.
5. Agent thực thi nhận các bước thao tác; assertions nằm ngoài working directory.
   Gate kết luận từ native tool events, không dựa vào lời agent tự báo.

Baseline yêu cầu là bản kỹ thuật trích và làm rõ từ tài liệu dự án, **chưa được
người nghiệm thu độc lập phê duyệt**. Độc lập ở đầu vào của designer và cách tính
oracle, không phải chứng nhận khách quan tuyệt đối. Sáu nhóm tính chất do người xây
bộ test xác định; model chưa tự khám phá mọi lỗi hay tự tạo oracle cho yêu cầu mới.

## Bảy ca đã chạy

| Mã | Tính chất | Kết quả | Tool events | Giây |
| :--- | :--- | :--- | ---: | ---: |
| MCP_SPEC_001 | roundtrip | PASS | 3 | 17.976 |
| MCP_SPEC_002 | roundtrip | PASS | 3 | 15.898 |
| MCP_SPEC_003 | isolation | PASS | 6 | 13.299 |
| MCP_SPEC_004 | rejected_write | PASS | 4 | 13.599 |
| MCP_SPEC_005 | linearity | PASS | 9 | 21.424 |
| MCP_SPEC_006 | exit_status | PASS | 5 | 9.577 |
| MCP_SPEC_007 | timeout | PASS | 5 | 84.339 |

Thời gian toàn bộ native suite: **176.692 giây**;
**35 tool events**. Đây không phải 35 testcase.
File rỗng và Unicode là hai ca riêng. Tính tuyến tính dùng các số `[12, -7, 5, 30]`:
đầu tiên **40**, sửa hệ số từ 1 sang 3 thì **120**, pull/stop rồi vẫn đọc được **120**.
Ca exit dùng mã **23**. Ca timeout đợi qua thời điểm child dự định ghi file rồi xác
nhận không có file ghi muộn và command tiếp theo thành công.

[Design đầu vào](../../../mcp-testing/spec/frozen/design.json) ·
[Expected đã đóng băng](baseline/scenario-pack/automation.json) ·
[Manifest](baseline/scenario-pack/manifest.json).

## Có phát hiện lỗi cài sẵn không

Dùng lại chính frozen pack và ca đã PASS, không đổi expected. Patch hành vi VFS
thật trong process của ba gateway riêng; không sửa response hay file log để tạo lỗi giả.
Production entrypoint không nạp patch và file source production không bị thay đổi.

| Lỗi cài sẵn | Ca phát hiện | Quan sát thực tế | Kết quả |
| :--- | :--- | :--- | :--- |
| `unicode_loss` | MCP_SPEC_002 | Ký tự có dấu bị mất, nội dung đọc khác input | KILLED |
| `empty_newline` | MCP_SPEC_001 | Expected chuỗi rỗng, actual là newline | KILLED |
| `shared_workspace` | MCP_SPEC_003 | Đọc workspace A trả `beta-payload-427` thay vì `alpha-payload-113` | KILLED |

Cả ba lượt mutant có runner **FAIL/exit 1 đúng chủ đích**, trong khi campaign
**PASS/exit 0** vì đã bắt đủ ba lỗi. Gate chỉ tính KILLED khi thứ tự/tool arguments
đúng và assertion output MCP sai; lỗi agent/provider/cleanup không được tính.
Đây là ba lỗi định hướng, chưa phải mutation score của toàn bộ implementation.

## Thành phần đã xây dựng

- `mcp-testing/spec/`: yêu cầu, hợp đồng công khai, prompt designer và frozen pack.
- `design_tests.py`: OpenCode designer không tool/MCP, output input-only.
- `spec_suite.py`: schema, kiểm tra coverage, compiler oracle và xác minh freeze.
- `run_tests.py --scenario-pack`: thực thi pack độc lập, lưu snapshot và provenance.
- `mutation_gateway.py` / `mutation_campaign.py`: ba backend mutants riêng, xác
  nhận baseline và gate phát hiện lỗi, cleanup theo deployment được sở hữu.
- `tests/test_spec_based.py`: 30 test mới; chặn oracle injection, expected bị sửa,
  thiếu coverage, truy cập tool của designer và false-positive mutant kill.
- Workflow **Specification-based MCP testing** chạy manual trên pack đã commit;
  tái sử dụng workflow OpenCode, cleanup và artifact có bằng chứng từng nhóm.

## Phân biệt local và GitHub

Kết quả 7 ca/3 mutants/314 pytest ở báo cáo này là **local**. Workflow mới đã được
triển khai nhưng **chưa push/chạy trên GitHub**. Lượt CI cũ
[48504878556](https://github.com/ntk223/DACN/actions/runs/48504878556) vẫn là bằng chứng
3 job SUCCESS của **bộ 15 ca trước**, không phải bằng chứng CI cho bộ spec-based mới.

Cách chạy: [hướng dẫn spec-based](../../testing/spec-based-testing.md).

## Slide trình bày

![Bộ 7 ca và ba lỗi cài sẵn được phát hiện](slide-spec-results.jpg)

[Ảnh luồng thiết kế độc lập](slide-independent-design.jpg) ·
[Bản trình chiếu HTML rút gọn](../../presentations/bao-cao-kiem-thu-sandbox-2026-12-10.html), slide 1 và 4.
