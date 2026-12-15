# Pipeline kiểm thử hệ thống — triển khai 15/12/2026

Luồng trên `main`:

```text
Push/PR → Autotest → Integration → MCP regression (không LLM)
                                     │ 14 regression + 7 frozen spec
                                     ↓ main
                                OpenCode MCP → Spec-based agent regression
                                     │                 │
              Tất cả job ────────────┴─────────────────┴→ System quality gate
              Mỗi tầng: báo cáo + artifact + cleanup
```

Các tầng kiểm thử chạy khi tầng trước đạt. Pull Request và nhánh `codex/**` thông
thường chạy ba tầng đầu; hai job LLM chạy trên `main`, không cấp secret cho PR.
Quality gate luôn chạy sau tất cả job: job bắt buộc phải SUCCESS; chỉ cho phép
agent/spec SKIPPED đúng với PR hoặc nhánh không phải main. FAIL/cancelled/missing
và SKIPPED ngoài điều kiện này đều làm gate đỏ.

| Job | Triển khai | Điều kiện đạt |
| :--- | :--- | :--- |
| Autotest | Ruff, build frontend, pytest backend; gate kiểm tra đủ test đại diện | Không failure/error/skip, không thiếu required test |
| Integration | Build image, Docker/MCP thật, gateway/DB riêng, workload Express và Python | Các integration và workload đều đạt |
| MCP regression (no LLM) | Thư viện MCP Python có sẵn gọi tool trên gateway/Docker riêng; 14 regression + 7 frozen spec | Hai suite PASS; dùng chung expected đã version hóa, không cần LLM key |
| OpenCode MCP | 15 ca regression cũ + 3 acceptance theo mục tiêu; native tool events | 17 ca required PASS; ca auth mặc định conditional SKIPPED |
| Spec-based regression | Verify frozen pack, chạy 7 ca rồi 3 backend mutants riêng | 7 ca PASS và 3 lỗi được phát hiện đúng bằng output assertions |
| System quality gate | Đối chiếu kết quả năm job theo event/ref | Đúng đủ các job bắt buộc; không che fail bằng skipped |

Số 17 required áp dụng khi auth chưa bật. Nếu bật trên target thật có auth, ca auth
trở thành required. Chưa triển khai/xác nhận RBAC; không coi ca SKIPPED là coverage.
Không cộng các nhóm pytest, workload và agent thành một tổng test.

## Áp dụng cách tổ chức của OpenSandbox

OpenSandbox tách [Server Tests](https://github.com/opensandbox-group/OpenSandbox/blob/main/.github/workflows/server-test.yml)
và [Real E2E](https://github.com/opensandbox-group/OpenSandbox/blob/main/.github/workflows/real-e2e.yml),
dùng [pytest trên server/Docker thật](https://github.com/opensandbox-group/OpenSandbox/blob/main/scripts/python-e2e.sh),
lưu log/cleanup khi lỗi và có job tổng hợp kết quả bắt buộc. Dự án áp dụng cách tách
tầng và gate này, sử dụng thư viện `mcp` đã có; không xây SDK riêng như OpenSandbox.

[scripts/mcp_regression.py](../../scripts/mcp_regression.py) nằm ngoài module native
OpenCode: initialize → khám phá tool → gọi các bước cố định → kiểm chứng response.
Nó dùng chung [validate_tool_calls](../../mcp-testing/scripts/validate_results.py)
với bộ agent, nhưng ghi `protocol.jsonl` thực, không tạo giả event hoặc final response
của agent. `$json` trong input được mã hóa thành chuỗi JSON; chương trình acceptance
lấy từ fixture đã commit. Không sinh expected dựa trên response của hệ thống.

- Cùng ca được chạy bằng hai driver phải đọc thành hai kết quả, không cộng thành số ca nghiệp vụ duy nhất.
- SDK/direct PASS và agent FAIL chỉ giúp khoanh vùng; vẫn cần xem input/arguments thực tế trước khi quy nguyên nhân.
- Timeout/rate limit LLM không ảnh hưởng tầng protocol; không chuyển lỗi provider thành kết luận sandbox sai.
- Auth rejection và ba goal vẫn được đánh giá riêng qua OpenCode; 14 ca protocol không tuyên bố bao phủ auth/goal.
- CI của tầng protocol chưa chạy ba mutants bằng Python; minh chứng local được lưu riêng. Job spec-agent vẫn giữ campaign hiện có.

## Acceptance theo mục tiêu

[goals.json](../../mcp-testing/scenarios/goals.json) chỉ đưa mục tiêu, dữ liệu và
điều kiện nghiệp vụ cho agent. Không cho sẵn danh sách tool phải gọi theo từng bước.

- `MCP_GOAL_001`: cập nhật cấu hình JSON, giữ các trường không liên quan.
- `MCP_GOAL_002`: agent tự viết chương trình, chạy **20 → 80**, pull/stop và đọc lại kết quả.
- `MCP_GOAL_003`: hai **workspace độc lập có ID riêng**, cập nhật A không ảnh hưởng B.

[validate_goals.py](../../mcp-testing/scripts/validate_goals.py) đối chiếu native events:
các ID phải được quan sát từ kết quả tạo workspace, thao tác nằm trong session được
sở hữu, output đúng và có các quan hệ trước/sau cần thiết. Chấp nhận edit hoặc
rewrite, quan sát trạng thái thêm, các định dạng JSON tương đương và việc bật
sandbox trước hoặc sau khi ghi source, miễn file đúng đã tồn tại trước khi chạy.

Ca chương trình yêu cầu chạy đúng file Python, không cho ghi giả `result.json` bằng
file tool. Đây là kiểm chứng luồng sử dụng sandbox, không phải chứng minh hình thức
rằng chương trình do agent viết đúng cho mọi input có thể có.

Oracle chương trình cho phép lệnh quan sát chỉ đọc theo ngữ pháp hẹp: `pwd`,
`ls` với các cờ liệt kê, `cat` các file input/source/result của bài, có thể nối
bằng `&&`. Không chấp nhận chuyển hướng, pipeline, shell expansion hoặc chương
trình khác. Chỉ output từ lời gọi chạy chính file Python được dùng làm bằng chứng
20/80; đọc hoặc in lại JSON không thay thế việc chạy chương trình.

## Traceability và bằng chứng

[requirements-map.json](../../mcp-testing/requirements-map.json) nối yêu cầu với
các mã testcase. Mỗi lượt chạy xuất:

- `selected-scenarios.json`: nhiệm vụ và oracle đã chọn trước khi chạy.
- `report.json`, `junit.xml`, `summary.md`: kết quả và chi tiết lỗi.
- `traceability.json`, `traceability.md`: yêu cầu → case → kết quả trong đúng run → log.
- `<case>/events.jsonl`, `result.json`: native tool history và expected/actual.
- `failure-details.json`: gom assertion thất bại và tool arguments; Summary cũng
  hiển thị nội dung này, giới hạn 60.000 ký tự, bản đầy đủ nằm trong artifact.

`NOT_SELECTED`/`NOT_EXECUTED` và auth `SKIPPED` không chuyển thành PASS. `PASS_SELECTED`
chỉ nói các ca đã chọn trong run này đạt, không khẳng định toàn bộ yêu cầu đã được
nghiệm thu. Artifacts có tên riêng cho regression/spec/gate-proof, lưu 14 ngày và
không kèm DB test. API key chỉ cấp qua environment/CI Secrets và được redact.

## Minh chứng quality gate âm

Workflow [gate-proof.yml](../../.github/workflows/gate-proof.yml) chỉ tự chạy khi
push nhánh `codex/gate-proof/**`; nhánh này được loại khỏi workflow chính. Workflow
cũng có thể dispatch thủ công. Nó dựng gateway test riêng với mutant `unicode_loss`,
chạy required case `MCP_SPEC_002` và **giữ nguyên expected**.

Kết quả mong đợi là workflow **FAIL/đỏ**, runner **exit 1** do assertion output MCP
sai. Không dùng `continue-on-error`, không đổi FAIL thành PASS. Cleanup, summary và
upload artifact vẫn chạy. Không bật mutant trong pipeline `main` thông thường.

Run đỏ chỉ được công nhận là bằng chứng gate khi lỗi đúng assertion bắt buộc; lỗi
cấu hình, provider, timeout hoặc thiếu artifact không phải minh chứng tương đương.
Mutation campaign ở job spec là bài khác: các ca mutant FAIL đúng chủ đích, campaign
PASS khi đã phát hiện đủ ba lỗi.

## Chạy local

Để học luồng mới, đọc theo thứ tự: `scripts/mcp_regression.py` (gọi giao thức thật)
→ JSON scenario (input và expected đã chốt) → `validate_tool_calls` (đối chiếu)
→ `protocol.jsonl`/`result.json` (bằng chứng) → `ci_quality_gate.py` (kết quả các job).
Hai lệnh protocol bên dưới không yêu cầu export LLM key; hai lệnh OpenCode cần
LLM environment theo README. Không coi replay offline hoặc fixture unit là agent run.

```bash
python scripts/verify.py --suite autotest --output-dir artifacts/new-autotest
python scripts/verify.py --suite integration --output-dir artifacts/new-integration
python mcp-testing/scripts/local_gateway.py start --output-dir .run/new-agent-gateway
```

Sau khi export endpoint từ `endpoints.json` và LLM environment theo
[mcp-testing/README.md](../../mcp-testing/README.md):

```bash
python mcp-testing/scripts/run_tests.py --output-dir artifacts/new-agent
python scripts/mcp_regression.py --output-dir artifacts/new-protocol
python scripts/mcp_regression.py --scenario-pack mcp-testing/spec/frozen --output-dir artifacts/new-protocol-spec
python mcp-testing/scripts/run_tests.py --scenario-pack mcp-testing/spec/frozen --output-dir artifacts/new-spec
python mcp-testing/scripts/mutation_campaign.py run --pack mcp-testing/spec/frozen --baseline-report artifacts/new-spec/report.json --output-dir artifacts/new-mutants
python mcp-testing/scripts/local_gateway.py stop --output-dir .run/new-agent-gateway
```

Luôn cleanup khi lỗi. Mỗi output directory phải mới. Sinh input bằng LLM là bước
chuẩn bị riêng; CI chỉ chạy pack đã version hóa, không sửa expected theo SUT.

## Phạm vi

Không kiểm thử UI hoặc tự nghiệm thu UAT. Baseline spec cần người nghiệm thu rà soát.
Gateway test riêng trong CI đáp ứng kiểm thử tự động; nếu cần kiểm tra một staging
deployment cụ thể, gọi reusable workflow với URL/health/allowlist của staging sau
job deploy. Không truy cập production.
