# Kiểm thử MCP độc lập từ đặc tả

Luồng này bổ sung cho bộ 15 kịch bản hiện có. Mục tiêu là tránh lấy hành vi đang
chạy của implementation làm expected result. Không thay thế bộ regression cũ.

```text
Yêu cầu + hợp đồng MCP + schema dữ liệu
  → OpenCode case-designer (không tool, không MCP, không source/log/test cũ)
  → 7 đề xuất dữ liệu/biến thể, không có expected hoặc command tùy ý
  → compiler oracle từ đặc tả
  → frozen pack + manifest SHA-256
  → OpenCode mcp-tester gọi MCP trên gateway Docker riêng
  → đối chiếu tool events → JSON / JUnit / Markdown
  → cùng pack trên 3 backend mutants để kiểm tra khả năng phát hiện lỗi
```

## Vai trò và mức độ độc lập

- **Bản yêu cầu:** [requirements.json](../../mcp-testing/spec/requirements.json), có
  mã yêu cầu và tham chiếu tài liệu thiết kế. Đây là baseline kỹ thuật cần giảng viên/
  chủ sản phẩm rà soát; chưa phải đặc tả được một bên độc lập nghiệm thu.
- **Hợp đồng công khai:** [contract.json](../../mcp-testing/spec/contract.json) chỉ mô tả
  tool, trường dữ liệu và quy ước cần kiểm tra. Không đọc thuật toán implementation.
- **Agent thiết kế:** chạy trong thư mục tạm ngoài checkout, state mới, không cấu hình
  MCP và deny toàn bộ tool. Chỉ nhận bundle tài liệu đính kèm. Runner kiểm tra native
  events để từ chối kết quả có tool call, lỗi provider hoặc chưa hoàn tất.
- **Oracle:** compiler tính expected từ input và quy tắc đã định nghĩa. Ví dụ nội
  dung đọc phải bằng nội dung đã ghi; phép tính đổi hệ số phải tuân theo tính tuyến
  tính. Không gọi hệ thống để học expected, không lấy lời PASS của agent.
- **Đóng băng:** lưu design, bundle đầu vào, ba file scenario và manifest. Trước/sau
  chạy đều kiểm tra hash, baseline và biên dịch lại để phát hiện expected bị sửa,
  kể cả khi người sửa cập nhật hash file. Hash không phải chữ ký duyệt của con người.

Agent đề xuất **dữ liệu và biến thể trong sáu nhóm tính chất được kiểm soát**, chưa
tự phát minh mọi loại test. Bổ sung tính chất mới cần bổ sung yêu cầu và oracle trước.
Lỗi test phải được phân tích, không tự chỉnh expected theo output để làm xanh.

## Bộ đầu tiên

| Ca | Yêu cầu | Điều cần đúng |
| :--- | :--- | :--- |
| MCP_SPEC_001 | REQ-VFS | Ghi/đọc file rỗng, vẫn chính xác zero byte |
| MCP_SPEC_002 | REQ-VFS | Unicode, dấu và newline được bảo toàn |
| MCP_SPEC_003 | REQ-ISOLATION | Cùng đường dẫn trong hai workspace không lẫn dữ liệu |
| MCP_SPEC_004 | REQ-PATH | Đường dẫn vượt workspace bị từ chối, file hợp lệ không đổi |
| MCP_SPEC_005 | REQ-SYNC | Tổng dữ liệu 40, đổi hệ số 1 → 3 cho 120; đọc sau pull/stop |
| MCP_SPEC_006 | REQ-EXIT | Exit 23 và stderr đúng, command tiếp theo vẫn chạy |
| MCP_SPEC_007 | REQ-TIMEOUT | Timeout dừng process con, không có file ghi muộn, command sau chạy |

Các giá trị cụ thể ở bảng thuộc [design đã đóng băng](../../mcp-testing/spec/frozen/design.json),
không được dùng làm mẫu đầu ra từ hệ thống cho lần sinh kế tiếp.

## Chạy local

Dùng môi trường đã cài theo [mcp-testing/README.md](../../mcp-testing/README.md).
Export `LLM_API_KEY`, `LLM_BASE_URL`, `LLM_MODEL` ở process environment; không ghi key
vào prompt hoặc source. Lệnh sinh sẽ gửi bundle đặc tả tới LLM provider đã cấu hình.
[Payload mẫu có thể rà soát](spec-designer-input.json).

Sinh một bản mới, kiểm tra và đóng băng trước khi chạy:

```bash
python mcp-testing/scripts/design_tests.py --seed 20261210 --output-dir artifacts/new-spec-design
python mcp-testing/scripts/spec_suite.py check --pack artifacts/new-spec-design/pack
```

Mỗi output directory phải mới. LLM seed là gợi ý đa dạng dữ liệu, không bảo đảm các
lần gọi model cho kết quả giống nhau. Pack đã đóng băng mới là bản tái lập để chạy.

Với bản đã lưu trong repository:

```bash
python mcp-testing/scripts/spec_suite.py check --pack mcp-testing/spec/frozen
python mcp-testing/scripts/local_gateway.py start --output-dir .run/spec-demo
```

Lấy `mcp_server_url`/`mcp_health_url` từ `.run/spec-demo/endpoints.json` và export
thành `MCP_SERVER_URL`/`MCP_HEALTH_URL`. Đặt `MCP_ENVIRONMENT=local`,
`MCP_ALLOWED_HOSTS=127.0.0.1,localhost`, `MAX_LLM_STEPS=30`, `TEST_TIMEOUT_SECONDS=300`.

```bash
python mcp-testing/scripts/run_tests.py --scenario-pack mcp-testing/spec/frozen --output-dir artifacts/new-spec-baseline
python mcp-testing/scripts/mutation_campaign.py run --pack mcp-testing/spec/frozen --baseline-report artifacts/new-spec-baseline/report.json --output-dir artifacts/new-spec-mutants
python mcp-testing/scripts/local_gateway.py stop --output-dir .run/spec-demo
```

Luôn chạy lệnh stop dù test lỗi. Nếu campaign bị ngắt:

```bash
python mcp-testing/scripts/mutation_campaign.py cleanup --output-dir artifacts/new-spec-mutants
```

## Kiểm chứng bằng lỗi cài sẵn

Campaign dựng ba gateway riêng và patch **hành vi lưu trữ thật trong process test**:
mất ký tự Unicode, đổi file rỗng thành newline, và ánh xạ các workspace vào chung DB.
Production entrypoint không import các patch này; không sửa file source production,
expected, log hay response fixtures để giả lập kết quả.

Chỉ tính **KILLED** khi cùng ca đã PASS ở baseline, sau đó chạy bằng OpenCode/MCP
trên mutant và FAIL ở assertion output của MCP. Sai thứ tự tool, lỗi LLM, thiếu
bằng chứng hoặc lỗi cleanup không được tính là bắt được mutant. Đây là kiểm tra
định hướng cho ba lỗi, không phải mutation score của toàn bộ hệ thống.

## GitHub Actions

Workflow manual **Specification-based MCP testing** tại
[spec-based-testing.yml](../../.github/workflows/spec-based-testing.yml) chạy pack
đã commit, rồi ba mutants. Tái sử dụng workflow OpenCode với `scenario_pack` và
`run_spec_mutations=true`. Kiểm tra pack trước khi chạy; cleanup luôn chạy; artifact
gồm pack, native events, kết quả baseline và mutant, không kèm DB test.

CI không tự sinh lại expected sau khi quan sát hệ thống. Từ triển khai 15/12, job
spec được nối sau OpenCode trong pipeline main; workflow manual vẫn giữ để chạy riêng.
OpenCode mặc định chạy 15 regression và 3 goal acceptance. Xem trạng thái run thực
tế trong báo cáo; không dùng run CI bộ cũ để kết luận bộ mới đã đạt.
[Triển khai pipeline](pipeline-implementation.md) ·
[Báo cáo local lịch sử 10/12](../reports/spec-based-2026-12-10/report.md).
