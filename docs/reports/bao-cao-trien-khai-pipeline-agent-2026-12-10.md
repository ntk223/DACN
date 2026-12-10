# Báo cáo triển khai pipeline kiểm thử và agent E2E

**Ngày báo cáo: 10/12/2026**

**Dự án: Sandbox Kit Clone**
**Phạm vi: backend, API và MCP; chưa kiểm thử giao diện.**

Đã xây dựng pipeline kiểm thử tự động và luồng agent thực hiện thao tác trên hệ thống
qua MCP. Hai job Autotest và Integration test đã chạy thành công trên GitHub Actions
ở phiên bản trước. Phần tích hợp agent mới đã triển khai và kiểm chứng tại local,
chưa push hoặc chạy trên GitHub.

## 1. Những công việc đã triển khai

| Công việc | Nội dung và kết quả triển khai |
| :--- | :--- |
| Chuẩn hóa môi trường | Khóa dependency bằng `uv.lock`; workflow cài Python 3.12, Node 22 và build image Docker phục vụ kiểm thử. |
| Tách workflow kiểm thử | Chia thành hai job Autotest và Integration test để theo dõi riêng. Integration chỉ chạy khi Autotest đạt. |
| Xây dựng Autotest | Kiểm tra mã nguồn, biên dịch frontend và chạy test backend: VFS, MCP/API, đồng bộ, vòng đời sandbox, recovery, TTL và policy. Biên dịch frontend không tính là test giao diện. |
| Xây dựng Integration test | Kiểm thử Docker và HTTP MCP thực tế; bổ sung workload Express và Python API chạy trong sandbox. |
| Tích hợp agent vào CI | Bổ sung job Agent E2E sau Integration trên nhánh `main`, dùng Codex Action và API key qua GitHub Secrets; hỗ trợ chạy thủ công. Mã workflow mới hiện ở local. |
| Ghi log và kiểm chứng | Xây dựng MCP relay ghi tên tool, tham số, kết quả và thời điểm gọi; verifier đối chiếu dữ liệu thực tế trước khi cleanup tài nguyên test. |
| Hoàn thiện kịch bản và báo cáo | Chuẩn hóa 32 nhóm kịch bản: 16 Autotest, 11 Integration, 5 Agent. AG-01 đã có runner; AG-02 đến AG-05 còn kế hoạch. Xuất báo cáo Markdown/JSON, JUnit và artifact riêng cho từng job. |

Luồng đã cấu hình cho `main`:

```text
Push code → Autotest → Integration test → Agent E2E → Báo cáo và artifact
```

## 2. Kịch bản agent đã kiểm thử

Agent thực hiện một luồng xuyên suốt, sử dụng workspace và Docker sandbox thật.
VFS là kho file trung tâm của hệ thống.

| Bước | Nội dung kiểm thử | Kết quả thực tế |
| :--- | :--- | :--- |
| 1 | Tạo workspace và ghi chương trình cùng dữ liệu đầu vào qua MCP | Tạo đúng một workspace, ghi được `app.py` và `input.json`. |
| 2 | Khởi động sandbox và chạy chương trình tính tổng từ 1 đến 10 | Chạy trong Docker, exit code 0, kết quả bằng **55**. |
| 3 | Pull kết quả về VFS và đọc file | Đọc đúng kết quả 55, đủ 10 số và đúng mã lượt chạy. |
| 4 | Sửa hệ số nhân từ 1 thành 2 qua MCP rồi chạy lại | Mã sửa được tự đẩy vào sandbox; kết quả bằng **110**. |
| 5 | Pull kết quả mới, dừng sandbox và đọc lại file | File trong VFS vẫn giữ kết quả 110 sau khi dừng. |
| 6 | Kiểm chứng trạng thái và tài nguyên | Database về `STANDBY`, không còn sandbox ID, container hoặc volume của phiên test. HTTP download trả đúng nội dung. |

Verifier đạt **12/12 điều kiện**, ghi nhận **14 lần gọi MCP**. PASS được quyết định
bằng code kiểm chứng dữ liệu, không dựa vào lời agent tự báo thành công.

## 3. Kết quả kiểm thử

| Nhóm kiểm chứng | Kết quả | Phạm vi |
| :--- | :--- | :--- |
| Backend không cần Docker | **237/237 PASS**, 0 fail/error/skip | Lượt local gần nhất, gồm 14 test mới cho phần agent CI. |
| Nhóm test pipeline và agent CI | **30/30 PASS** | Đã nằm trong 237 test phía trên, không cộng thêm vào tổng. |
| Agent Codex thật qua MCP và Docker | **12/12 điều kiện PASS** | Một kịch bản AG-01 tại local, 14 lần gọi tool. |
| Cấu hình TOML cuối cùng và MCP relay | **12/12 điều kiện PASS** | Chạy bằng SDK để kiểm tra hạ tầng; không tính là agent AI. |
| Trường hợp thiếu API key | **Đúng kỳ vọng** | Trả exit code 1, trạng thái `BLOCKED`, không tạo kết quả PASS giả. |
| Ruff, actionlint và danh mục kịch bản | **PASS** | Kiểm tra mã nguồn, cú pháp workflow và tính nhất quán tài liệu. |

Một lượt backend ban đầu trong môi trường thực thi hạn chế bị timeout sau 300 giây;
lượt này được giữ là FAIL trong minh chứng. Chạy lại ngoài môi trường hạn chế đạt
237/237 như bảng trên.

Bộ Integration hiện có 9 test Docker, 22 test Express và 88 kịch bản Python API.
Các bộ này đã được kiểm chứng ở những lượt trước; không chạy lại toàn bộ trong lượt
bổ sung agent CI này và không cộng vào số 237 phía trên.

## 4. Trạng thái triển khai và công việc tiếp theo

- **Đã chạy trên GitHub:** hai job Autotest và Integration test ở commit `6a854f8`,
  [workflow run thành công](https://github.com/ntk223/DACN/actions/runs/48352619115).
- **Đã hoàn thiện tại local:** job Agent E2E, MCP relay, verifier, log và báo cáo;
  chưa có lượt agent GitHub Actions thành công để xác nhận.
- **Cần làm tiếp:** cấu hình secret `OPENAI_API_KEY`, push workflow mới và chạy
  GitHub Actions để kiểm chứng toàn bộ ba job.
- **Phần mở rộng:** triển khai AG-02 đến AG-05 cho dữ liệu sai, xóa hàng loạt,
  pause/resume và phục hồi sau khi gateway bị tắt. UAT cần được thực hiện và xác nhận riêng.

## 5. Minh chứng và tài liệu

- [Kết quả backend 237 test](agent-ci-2026-12-10/backend/summary.md).
- [Kết quả 12 điều kiện của agent thật](agent-ci-2026-12-10/agent-local/report.md).
- [Log tool đã gọi](agent-ci-2026-12-10/agent-local/tool-calls.json).
- [Báo cáo kỹ thuật và các lượt kiểm chứng](agent-ci-2026-12-10/report.md).
- [Danh mục kịch bản kiểm thử](../testing/test-scenarios.md).
- [Hướng dẫn vận hành pipeline](../testing/README.md).
