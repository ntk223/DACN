# Kết quả OpenCode thao tác sandbox qua Viettel Gateway

**Ngày: 10/12/2026.** Đã chạy OpenCode V2 với model `viettel/glm-5.3-flash`
(upstream `zai-org/GLM-5.3-Flash`) qua Viettel Gateway và MCP/Docker thật.
Lượt thứ hai đạt **12/12 điều kiện verifier, 14 lần gọi MCP**.

## Luồng đã chạy

```text
OpenCode → GLM qua Viettel Gateway → MCP audit relay → HTTP gateway → Docker sandbox
                                                           ↓
                                              Verifier kiểm tra DB và VFS
```

Mỗi lượt dùng gateway, database và cổng riêng; không phụ thuộc server ở cổng 8000.
Key lấy từ cấu hình Viettel có sẵn của OpenCode, không chép vào prompt hoặc báo cáo.

| Kịch bản | Kết quả lượt thứ hai |
| :--- | :--- |
| Tạo workspace và ghi chương trình/dữ liệu qua MCP | PASS, tạo đúng một workspace; chỉ ghi app.py và input.json. |
| Start Docker sandbox và chạy Python tính tổng 1 đến 10 | PASS, exit code 0, stdout và result.json có tổng **55**, count 10. |
| Pull kết quả về VFS rồi đọc qua MCP | PASS, nội dung và mã lượt chạy đúng. |
| Sửa hệ số nhân từ 1 thành 2 qua file_edit | PASS, thay đổi được tự push trước lệnh kế tiếp. |
| Chạy lại và pull kết quả mới | PASS, exit code 0, kết quả **110**. |
| Dừng sandbox và đọc file sau stop | PASS, file trong VFS vẫn giữ kết quả 110. |
| Đối chiếu DB, Docker và HTTP download | PASS, DB về STANDBY, bỏ sandbox ID, không còn container/volume của phiên test; download trả đúng JSON. |

## Hai lượt thực thi và lỗi đã phát hiện

| Lượt | Kết quả | Diễn giải |
| :--- | :--- | :--- |
| [Lượt đầu](first/report.md) | **FAIL**, 15 MCP calls | Model truyền cwd=/workspace, lệnh đầu exit -1 do API dùng đường dẫn tương đối. Model tự thử lại và hoàn thành luồng 55 → 110; lượt vẫn không đạt. Verifier cũ dừng ở 4/5 điều kiện đã đánh giá vì parse stdout trống gây JSONDecodeError. |
| [Lượt thứ hai](second/report.md) | **PASS 12/12**, 14 MCP calls | Prompt nêu rõ bỏ cwd hoặc dùng chuỗi rỗng; hai lệnh đều exit 0, không cần thử lại. |

Đã giữ nguyên bằng chứng lượt lỗi. Điều chỉnh prompt để nói rõ hợp đồng cwd và
yêu cầu dừng khi command lỗi. Sửa verifier để xử lý stdout không phải JSON thành
điều kiện không đạt, tiếp tục đánh giá các điều kiện khác; error_detail hoặc command
exit khác 0 cũng làm điều kiện thành công của tool không đạt. Không nới gate để
chấp nhận lượt có lệnh lỗi.

## Mã và regression test đã bổ sung

- `scripts/demo_opencode.py`: driver OpenCode, nhận key từ môi trường hoặc cấu hình
  Viettel đã lưu có endpoint khớp; dùng standalone server, gateway riêng, relay,
  timeout, log, verifier và cleanup. Report ghi driver opencode và model thực tế đã chọn.
- `agent_ci.py`: hỗ trợ nhãn driver opencode; không truyền VIETTEL_API_KEY vào gateway.
- Bổ sung kiểm tra verifier gặp command lỗi/stdout trống, không dùng key của endpoint
  khác và che key trong log stdout/stderr.
- [Backend regression](backend/summary.md): **241/241 PASS**, 0 fail/error/skip.
- [Nhóm test pipeline/agent](unit/pytest.xml): **34/34 PASS**, đã nằm trong 241 test,
  không cộng thêm vào tổng. Ruff và kiểm tra danh mục kịch bản đều đạt.

## Chạy lại và minh chứng

```bash
uv run --frozen --extra test --extra docker python scripts/demo_opencode.py
```

Yêu cầu OpenCode, key Viettel hợp lệ, Docker và image sandbox-kit/sandbox:w2.
Mỗi lần chạy tạo thư mục artifact mới. Lượt này chạy local, chưa chuyển workflow
GitHub từ Codex Action sang OpenCode và chưa chạy CI bằng Viettel.

- [Report JSON lượt đạt](second/report.json).
- [Tên tool, tham số và kết quả trả về](second/tool-calls.json).
- [MCP audit có thời điểm gọi](second/mcp-audit.jsonl).
- [OpenCode JSON events](second/agent-events.jsonl).
- [Gateway log](second/server.log).
- [Prompt dùng ở lượt đạt](second/prompt.txt).
- [Hướng dẫn provider và driver](../../testing/viettel-agent.md).
