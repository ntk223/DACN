# Cấu hình GLM qua Viettel Gateway để kiểm thử MCP

**CI hiện hành:** dùng [module MCP Automation native](../../mcp-testing/README.md),
custom agent mcp-tester và JSON scenarios. Workflow đã chuyển sang OpenCode; phần
demo relay dưới đây được giữ để tái hiện các lượt kiểm thử trước đó.

Luồng sử dụng: **OpenCode → Viettel Gateway → GLM chọn tool → OpenCode gọi MCP → Docker/VFS**.
Model sinh yêu cầu gọi tool; OpenCode là runtime thực thi các yêu cầu đó. Gateway MCP
vẫn thuộc hệ thống cần kiểm thử.

Đã chuẩn bị [cấu hình mẫu](../../examples/viettel-agent/opencode.json) cho OpenCode V2
(máy hiện tại: 2.4.5), giữ nguyên endpoint và model ID người dùng cung cấp.
Cấu hình tham chiếu biến môi trường, không chứa API key thật.
Cấu hình đã được xác thực với JSON Schema chính thức của OpenCode. Đã chạy OpenCode
và GLM thật qua Viettel Gateway: lượt AG-01 thứ hai đạt 12/12 điều kiện, 14 MCP calls.
[Báo cáo và log của hai lượt thử](../reports/opencode-viettel-2026-12-10/report.md).

## 1. Khai báo key và MCP endpoint

Trong terminal chạy OpenCode, đặt biến `VIETTEL_API_KEY` bằng key hợp lệ do Viettel cấp.
Ví dụ nhập kín trên zsh, tránh ghi giá trị key trực tiếp trong lệnh:

```zsh
read -rs 'VIETTEL_API_KEY?Viettel API key: '
export VIETTEL_API_KEY
echo
export SANDBOX_MCP_URL='http://127.0.0.1:8000/mcp/'
```

Gateway phải đang chạy với Docker provider và image sandbox đã build nếu muốn chạy
chương trình trong container. Nếu đã có server ở cổng 8000, dùng server đó; không mở
tiến trình gateway thứ hai trên cùng database.

Chạy từ thư mục cấu hình mẫu để OpenCode nhận đúng provider:

```bash
cd /home/ntkien/VDT-2026/sandbox-kit-clone/examples/viettel-agent
opencode models --standalone
opencode mcp list --standalone
```

Model chọn trong CLI là `viettel/glm-5.3-flash`. Giá trị gửi tới API là
`zai-org/GLM-5.3-Flash`. Cấu hình OpenCode V2 dùng `providers` và `mcp.servers`.
`capabilities.tools=true` khai báo khả năng cho runtime; không bổ sung tool calling
cho gateway nếu API upstream chưa hỗ trợ.

## 2. Chạy thử từng mức

Kiểm tra xác thực và model trước, chưa thay đổi hệ thống:

```bash
opencode run --standalone --model viettel/glm-5.3-flash \
  'Không gọi tool. Chỉ trả lời: LLM connection OK.'
```

Sau đó kiểm tra model có gọi được MCP. Lệnh dưới tạo một workspace test mới:

```bash
opencode run --standalone --format json --model viettel/glm-5.3-flash \
  'Chỉ dùng MCP e2e. Gọi workspace_create đúng một lần với name=viettel-smoke, sau đó sandbox_status bằng session_id vừa nhận. Báo ID và kết quả thực tế; dừng nếu tool lỗi.'
```

Chỉ coi mức này đạt khi log thể hiện tool thực sự được gọi và trả kết quả. Một câu
trả lời bằng chữ rằng đã tạo workspace chưa đủ để xác nhận.

Cấu hình mẫu cấp phép 10 tool của kịch bản AG-01; các action khác mặc định bị chặn.
Đây là bước kiểm tra kết nối trực tiếp, chưa sử dụng audit relay hoặc verifier 12
điều kiện của pipeline. Không dùng kết quả bước này thay cho báo cáo E2E.

## 3. Tích hợp vào pipeline hiện có

Đã có driver local dùng lại gateway, MCP audit relay và verifier của AG-01:

```bash
cd /home/ntkien/VDT-2026/sandbox-kit-clone
uv run --frozen --extra test --extra docker python scripts/demo_opencode.py
```

Yêu cầu: OpenCode V2, Docker, image `sandbox-kit/sandbox:w2` đã build và key hợp lệ.
Ưu tiên `VIETTEL_API_KEY`; nếu biến chưa có, runner có thể dùng key của provider
`viettel` đã lưu trong OpenCode khi baseURL khớp endpoint Viettel. Key không được
chép vào prompt/config/report. State nội bộ OpenCode đặt trong `.run`, ngoài artifact.
Mỗi lượt tạo thư mục/cổng/database riêng; không cần mở gateway ở cổng 8000.

Có thể truyền `--output-dir artifacts/my-new-run`, `--image <tag>` hoặc `--timeout 420`.
Thư mục output phải chưa tồn tại. `report.json/md`, `mcp-audit.jsonl`, `tool-calls.json`,
`agent-events.jsonl`, `agent-stderr.log` và `server.log` lưu tại thư mục run.

Runner hiện thực các bước:

1. Dựng gateway/database/cổng riêng như bước prepare hiện tại.
2. Tạo cấu hình OpenCode trỏ MCP local vào `scripts/agent_mcp_relay.py`; relay chuyển
   tiếp tới gateway HTTP thật và ghi `mcp-audit.jsonl` theo định dạng verifier đang đọc.
3. Chạy `opencode run --standalone --format json --model viettel/glm-5.3-flash`
   với prompt AG-01 do `scenario_prompt` sinh.
4. Ghi driver `opencode`, model và trạng thái chạy; verifier kiểm tra 12 điều kiện
   trước cleanup. Provider lỗi, thiếu bằng chứng hoặc command lỗi đều không đạt.

Workflow GitHub hiện gọi `mcp-testing/scripts/run_tests.py`, không dùng demo relay
phía trên. Cấu hình secret `LLM_API_KEY` hoặc `VIETTEL_API_KEY`; xem README module
cho biến môi trường, gate và reports. Chưa chạy GitHub CI bằng Viettel. Nếu gateway
giới hạn mạng nội bộ/VPN, runner CI phải nằm trong mạng truy cập được endpoint.

MCP `command_run.cwd` là đường dẫn tương đối: bỏ tham số hoặc dùng chuỗi rỗng để
chạy ở workspace root. Không truyền `/workspace`. Prompt AG-01 đã nêu rõ quy tắc
này; lượt đầu truyền sai cwd được giữ là FAIL trong minh chứng.

## 4. Nguồn cấu hình

- [OpenCode custom models](https://opencode.ai/docs/models/#compatible).
- [MCP servers và cấu hình V2](https://opencode.ai/docs/mcp-servers/).
- [Biến môi trường](https://opencode.ai/docs/config/#env-vars).
- [CLI và standalone trong CI](https://opencode.ai/docs/cli/commands/#ci).
