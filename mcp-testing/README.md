# MCP Automation Testing bằng OpenCode

Module độc lập kiểm thử Sandbox MCP Server sau deploy, dùng **OpenCode 2.4.5** làm
runtime duy nhất. Không xây MCP client, MCP proxy/server, framework hoặc agent con.
Agent không chạy unit/UI test, code review hay sửa source của hệ thống.

Bộ regression gọi trực tiếp giao thức bằng thư viện MCP Python nằm **ngoài module
native OpenCode** tại [scripts/mcp_regression.py](../scripts/mcp_regression.py).
Nó không dùng LLM, không xây SDK/proxy riêng và không tạo giả native agent events.
CI chạy 14 regression + 7 frozen spec ở tầng này trước tầng OpenCode; cùng case
được chạy qua hai driver phải đọc thành hai kết quả riêng, không cộng coverage.

```text
Deploy Sandbox → HTTP health → OpenCode mcp-tester → Sandbox MCP
              → native tool events → deterministic assertions → JSON/JUnit/summary → quality gate
```

## Thành phần và hợp đồng đã xác minh

- Server hiện tại dùng FastMCP, stateless Streamable HTTP tại `/mcp/`, health tại
  `/health`. Có 15 tool được đăng ký; input schemas do FastMCP sinh. Server hiện
  không công bố outputSchema cho các tool; scenario định nghĩa expected outputs.
- OpenCode tự initialize, khám phá tool/schema và gọi tool. Runner chỉ khởi chạy CLI
  một lần cho mỗi scenario và đọc `--format json`, không dispatch MCP tool.
- Custom primary agent **mcp-tester** được cấu hình trong `opencode.json`; runner
  nạp system prompt từ `agents/mcp-tester.md`, truyền bài test bằng `--file`.
  Expected assertions không được gửi cho model và nằm ngoài work directory của agent.
- Đã xác minh native CLI events có `tool_use.part.tool`, `state.input`, `state.output`,
  `state.status`, ID/thời điểm; `step_start`, `step_finish` và `text`. Không parse
  lời agent thành các tool call giả. Sửa CLI/version phải cập nhật parser và fixture tests.
- Allowlist được sinh từ tên tool của từng scenario, không chép định nghĩa/schema
  của toàn bộ MCP tools vào agent. Shell, edit host files, web và subagent mặc định deny.

## Cài đặt và chạy với MCP đã deploy

Từ thư mục gốc repository:

```bash
uv sync --frozen --extra test --extra docker
npm install --global @opencode/cli@2.4.5
```

CI dùng môi trường khóa của repository. Nếu tách module ra ngoài, cài các dependency
Python trong `requirements.txt`. Module chạy với Python 3.11 trở lên; CI dùng 3.12.

Khai báo biến theo `.env.example`. Runner không tự đọc `.env`; phải export biến
trong terminal hoặc cấp qua CI Secrets. Ví dụ nhập key kín trên zsh:

```zsh
read -rs 'LLM_API_KEY?Viettel API key: '
export LLM_API_KEY
echo
export LLM_BASE_URL='https://netmind.viettel.vn/gateway/v1'
export LLM_MODEL='zai-org/GLM-5.3-Flash'
export MCP_SERVER_URL='http://127.0.0.1:8000/mcp/'
export MCP_ENVIRONMENT='local'
export MCP_ALLOWED_HOSTS='127.0.0.1,localhost'
export TEST_TIMEOUT_SECONDS='300'
export MAX_LLM_STEPS='30'
```

```bash
uv run --frozen --extra test --extra docker python mcp-testing/scripts/run_tests.py
uv run --frozen --extra test --extra docker python mcp-testing/scripts/run_tests.py --suite integration
uv run --frozen --extra test --extra docker python mcp-testing/scripts/run_tests.py --case MCP_AUTO_001 --output-dir artifacts/my-new-run
```

Output directory phải chưa tồn tại. Mặc định lưu trong `mcp-testing/reports/<run-id>`
(gitignored). Không cần OpenAI API key hoặc tài khoản Codex.

Với staging, đặt `MCP_ENVIRONMENT=staging`, URL HTTPS và `MCP_ALLOWED_HOSTS` là tên
host chính xác được phép. Có thể chỉ định `MCP_HEALTH_URL`, nhưng phải cùng origin
và trả HTTP 200 với JSON `status=ok`. `MCP_ACCESS_TOKEN` được chuyển thành Bearer
header của riêng kết nối MCP, không đưa vào prompt/model settings.

## Deploy gateway test tại local hoặc CI

Không dùng database/port đang chạy của người dùng. Hai lệnh này triển khai và dọn
đúng gateway thật của project bằng helper hiện có, không tạo một MCP implementation khác:

```bash
docker build -t sandbox-kit/sandbox:w2 -f sandbox-image/Dockerfile .
uv run --frozen --extra test --extra docker python mcp-testing/scripts/local_gateway.py start --output-dir .run/my-mcp-deployment
```

Lấy hai URL được in ra hoặc trong `endpoints.json`, export thành `MCP_SERVER_URL`
và `MCP_HEALTH_URL`, rồi chạy runner. Sau khi xong, kể cả test lỗi:

```bash
uv run --frozen --extra test --extra docker python mcp-testing/scripts/local_gateway.py stop --output-dir .run/my-mcp-deployment
```

Helper dọn Docker resources theo session trong database riêng của deployment;
không quét/xóa sandbox khác. Agent bình thường thực hiện cleanup qua MCP trong
scenario. Khi có lỗi sau start, runner thử một thao tác stop bù cho session thực sự
quan sát được; không tự retry bài test. Cleanup bù có budget 30 giây/4 model steps.

## Scenario và assertions

Pipeline hiện tại: [cách triển khai và quality gate](../docs/testing/pipeline-implementation.md).
Bộ mặc định có **18 ca**: 15 ca regression bên dưới và 3 acceptance theo mục tiêu
trong `scenarios/goals.json`. `--case MCP_GOAL_001` (hoặc 002/003) chạy riêng từng ca.
Agent tự chọn tool; oracle kiểm tra outcome và các quan hệ trước/sau cần thiết,
cho phép plan tương đương hợp lệ. Auth chưa bật vẫn ghi SKIPPED riêng.

Đã bổ sung luồng [kiểm thử độc lập từ đặc tả](../docs/testing/spec-based-testing.md):
OpenCode không có tool/MCP chỉ đề xuất dữ liệu; compiler tính expected từ yêu cầu,
đóng băng bằng hash rồi mới chạy native MCP. Bộ đầu gồm **7 ca riêng** và kiểm tra
khả năng phát hiện **3 lỗi backend cài sẵn**, không cộng vào 15 ca mặc định bên dưới.
Chạy bằng `run_tests.py --scenario-pack mcp-testing/spec/frozen`; workflow manual
`Specification-based MCP testing` xác minh pack và chạy thêm mutation checks.
Job `Specification-based regression` cũng chạy sau job agent trong pipeline main.

| Case | Nhóm | Kiểm chứng | Mặc định |
| :--- | :--- | :--- | :--- |
| MCP_INT_001 | Integration | Kết nối/initialize/discovery qua native client; create → status STANDBY | Required |
| MCP_INT_002 | Integration | Session không tồn tại trả session_not_found | Required |
| MCP_INT_003 | Integration | Bằng chứng runtime từ chối truy cập MCP không xác thực | SKIPPED nếu chưa bật auth |
| MCP_AUTO_001 | Automation | Tạo, ghi, đọc, sửa và đọc lại file VFS; đối chiếu ID và nội dung | Required |
| MCP_AUTO_002 | Automation | conflict_policy sai trả invalid_request | Required |
| MCP_AUTO_003 | Automation | Path traversal bị chặn bằng invalid_path | Required |
| MCP_AUTO_004 | Automation | Bỏ required path của file_read, native runtime báo validation error | Required |
| MCP_AUTO_005 | Automation | Pause/resume giữ dữ liệu và sandbox ID; command khi PAUSED bị chặn; renew tăng expiry đúng 120 giây | Required |
| MCP_AUTO_006 | Automation | Command exit 7 giữ đúng stderr; command tiếp theo vẫn thành công | Required |
| MCP_AUTO_007 | Automation | Timeout 1 giây kill cả process con; không ghi file muộn; command sau vẫn chạy được | Required |
| MCP_AUTO_008 | Automation | Sau start: tạo/sửa/xóa VFS, pending 2 put/1 delete; auto push và pull kết quả; đọc sau stop | Required |
| MCP_AUTO_009 | Automation | Hai workspace cùng tên file, nội dung và output tách biệt; kiểm tra đọc chéo bị file_not_found | Required |
| MCP_AUTO_010 | Automation | Conflict modify_vs_modify với sandbox_wins được báo và bản sandbox về VFS | Required |
| MCP_AUTO_011 | Automation | Policy error chặn pull/command/stop; giữ dữ liệu; giải quyết conflict và stop không force | Required |
| MCP_ACC_001 | Acceptance | Python chạy ra 55 → sửa → tự push → chạy ra 110 → pull/stop/đọc lại | Required |

Bảng regression trên có **15 ca**, gồm **14 ca bắt buộc** và một ca auth tùy điều kiện.
Thêm 3 goal acceptance thì bộ mặc định là **18 ca, 17 required** khi auth chưa bật.
Kịch bản hai workspace chỉ kiểm tra cô lập dữ liệu và giữ đúng ID, không phải bài
kiểm thử đồng thời hoặc vượt ranh giới bảo mật của container.

Mỗi JSON case có ID, category, description, natural-language prompt, expected tool
calls/arguments/output/error, timeout, severity, required, setup và cleanup.
`capture` giữ ID từ kết quả tool thật; `{{sid}}`, `{{wid}}`, `{{run_id}}` được bind
bằng code. Không lấy ID do agent tự khai để thay bằng chứng.

Assertions kiểm tra đúng thứ tự/số lần gọi (thừa/thiếu đều fail), arguments và optional
defaults, output subset/schema, JSON trong stdout/file, error code và trạng thái
tool. `$json`, `$regex`, `$contains`, `$in` chỉ là matcher dữ liệu, không thực thi code.
Final response cần một JSON object có test_id/observations/errors; có thể nằm trong
một fenced JSON block hoặc là object hoàn chỉnh cuối phần giải thích. Không nhận
nhiều report mâu thuẫn. Các lời PASS/FAIL của model không quyết định quality gate.

`$datetime_delta: {"from": "{{expiry_before}}", "seconds": 120}` so sánh thời điểm
ISO có timezone từ tool event, yêu cầu expiry tăng chính xác 120 giây. Mốc không đổi,
sai mức tăng hoặc thiếu timezone đều không đạt; lời agent báo gia hạn không thay thế assertion.

`MAX_LLM_STEPS` mặc định 20, giới hạn tối đa 30; mỗi case còn có budget riêng.
Với bộ 15 ca, đặt `MAX_LLM_STEPS=30` như ví dụ; CI đã dùng mức này. Giữ mức thấp hơn
là giới hạn có chủ đích và có thể dừng các ca dài như cô lập hai workspace.
OpenCode áp dụng `steps`, runner cũng dừng process khi số `step_start` vượt budget,
quá timeout hoặc log lớn hơn 16 MiB. Cleanup bù có budget riêng như trên. Đây là giới
hạn logical model steps; CLI không cung cấp số HTTP retry nội bộ hoặc chi phí billing.
Runner không tự retry CLI/case hoặc replay các thao tác có side effects.

## Reports và exit codes

- `report.json`: tổng hợp PASS/FAIL/ERROR/SKIPPED, required/severity, duration,
  assertions expected/actual, error category, tool history và source/scenario hashes.
- `junit.xml`: testcase theo category; failures/errors/skips và thời lượng cho CI.
- `summary.md`: bảng kết quả dễ đọc.
- `<case>/events.jsonl`, `stderr.log`, `result.json`: native CLI evidence đã redact key.
- `<case>/task.txt`: nhiệm vụ thực tế gửi model; các command input scripted được
  bổ sung dưới dạng khối nguyên văn để tránh model sửa nháy/escape. Không chứa
  response oracle hoặc kế hoạch bắt buộc của goal acceptance; frozen pack không đổi.
  Không upload state/config cache của OpenCode; state tạm bị xóa khi kết thúc runner.

| Exit | Ý nghĩa |
| :--- | :--- |
| 0 | Tất cả case required đạt; ca auth chưa bật được ghi skip riêng |
| 1 | Có required test fail/skip, thiếu bằng chứng hoặc lựa chọn không có test thực thi |
| 2 | Lỗi cấu hình, môi trường, health, CLI/version hoặc LLM/runtime |

Một expected error được xác nhận đúng vẫn là test PASS. Các assertion sai tool/order/
arguments được gắn nhóm agent; lỗi thực thi/output/error contract được gắn nhóm MCP.
Lỗi prerequisite/provider được giữ riêng. Báo cáo không cộng pytest và các điều kiện
test demo cũ vào số case của module.

## GitHub Actions

Workflow [agent-e2e.yml](../.github/workflows/agent-e2e.yml) chạy sau MCP regression không LLM
trên `main`: cài OpenCode đã pin → build/deploy gateway test → health/scenarios →
cleanup luôn chạy → summary/artifact `opencode-mcp-<run>-<attempt>` giữ 14 ngày.
Hai job Autotest/Integration hiện có được giữ nguyên. PR không nhận LLM credentials.
Job agent có giới hạn 40 phút; bước scenarios tối đa 30 phút để dành thời gian cho
cleanup và upload artifact ngay cả khi bộ scenario bị timeout.

Cấu hình repository secret **LLM_API_KEY** (hoặc **VIETTEL_API_KEY**). Có thể đặt
repository variables **LLM_BASE_URL**, **LLM_MODEL**; mặc định là Viettel/GLM phía trên.
Key chỉ cấp cho bước test. Không ghi key vào `.env.example`, source hoặc artifact.

Với deployment staging bên ngoài, gọi reusable workflow sau job deploy của bạn:

```yaml
mcp-test:
  needs: deploy
  uses: ./.github/workflows/agent-e2e.yml
  with:
    mcp_server_url: https://sandbox-staging.example/mcp/
    mcp_environment: staging
    mcp_allowed_hosts: sandbox-staging.example
    mcp_auth_required: true
  secrets:
    LLM_API_KEY: ${{ secrets.LLM_API_KEY }}
    MCP_ACCESS_TOKEN: ${{ secrets.MCP_ACCESS_TOKEN }}
```

Khi URL staging được truyền vào, workflow không tự deploy/stop remote server. Host
phải nằm trong allowlist; địa chỉ có credentials/query và môi trường production bị từ chối.
Workflow hiện giới hạn `main` tin cậy. Secret/quota và khả năng kết nối mạng của runner
phải hợp lệ; repo chưa có deployment staging thực tế để tự suy ra URL.

## Assumptions và giới hạn MVP

- MCP gateway hiện có config api_key nhưng chưa có middleware auth tương ứng. Vì
  vậy auth case mặc định skip, không được tính coverage. Chỉ bật `MCP_AUTH_REQUIRED`
  trên target thực sự có auth; ca này khi bật trở thành required và phải có bằng
  chứng lỗi auth từ native runtime, không lấy lời model. Chưa kiểm chứng ca auth trên
  staging có auth; runtime che chi tiết lỗi thì gate sẽ fail closed.
  Chưa kiểm thử phân quyền theo role/RBAC của server.
- Thiếu required parameter được kiểm tra tại native tool/input-validation boundary,
  không khẳng định payload không hợp lệ đã được gửi tới MCP server.
- Initialize/discovery được OpenCode thực hiện và chứng minh qua tool execution;
  module chưa kiểm tra packet-level protocol conformance. Native `mcp.list`/API ở
  phiên bản đã thử có thể trả inventory rỗng trước khi run kích hoạt project, nên
  không dùng kết quả đó để tuyên bố discovery PASS.
- Allowlist/environment là cấu hình do operator tin cậy quản lý, không phải chứng
  nhận tự động một hostname thực sự là staging. Agent không có quyền đổi cấu hình.
- Workspace VFS test chưa có tool xóa workspace; local CI data là disposable. Staging
  cần chính sách retention. Nếu bị ngắt trước khi nhận ID, không dọn mù tài nguyên
  chưa xác định; operator phải đối chiếu session log/TTL.
- Không tự retry test để che flaky agent/provider. Acceptance tự động hỗ trợ UAT,
  không thay thế nghiệm thu của người dùng.
- MVP được kiểm chứng trên Linux; quản lý process group/selectors và helper deploy
  dùng cơ chế POSIX/Linux. Chưa xác nhận runner Windows.

Tài liệu đã đối chiếu: [Agents](https://opencode.ai/docs/agents/),
[CLI](https://opencode.ai/docs/cli/commands/), [MCP](https://opencode.ai/docs/mcp-servers/),
[Config](https://opencode.ai/docs/config/).
