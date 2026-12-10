# Kết quả chạy CI trên GitHub Actions

**Kết quả: SUCCESS — chạy thực tế trên GitHub, không phải kết quả local.**

- Workflow: **System verification**, run #1.
- [Xem run trên GitHub](https://github.com/ntk223/DACN/actions/runs/48348144888).
- Commit: [`bda39b5`](https://github.com/ntk223/DACN/commit/bda39b5240a0df7fb08a6499e077d6b6d244ab26).
- Nhánh: `main`; sự kiện: `push`.
- Bắt đầu: 23:22:15 09/12/2026; hoàn tất cập nhật: 23:23:48 09/12/2026 (UTC+7).
- Thời gian từ tạo run đến cập nhật hoàn tất: 93 giây.
- Runner cấu hình: ubuntu-24.04; Python 3.12; Node 22; dependency cài theo uv.lock.

## Trạng thái từng bước

| Bước | Kết quả |
| :--- | :--- |
| Set up job | success |
| Run actions/checkout@v7 | success |
| Run actions/setup-python@v7 | success |
| Run actions/setup-node@v7 | success |
| Install locked Python environment | success |
| Verify system and application workloads | success |
| Publish job summary | success |
| Upload test evidence | success |
| Post Run actions/setup-node@v7 | success |
| Post Run actions/setup-python@v7 | success |
| Post Run actions/checkout@v7 | success |
| Complete job | success |

Bước Verify system and application workloads chạy pipeline xác định: lint/build, pytest core, Docker integration, workload Express/Python, gateway riêng và cleanup. Pipeline trả exit 0 khi mọi stage bắt buộc đạt.

## Minh chứng được upload

- Artifact: `system-verification-48348144888-1`; ID `16307205443`; kích thước 209,573 bytes; chưa hết hạn tại lúc kiểm tra.

Mở trang run → mục Artifacts để tải báo cáo summary.md/JSON, JUnit và log. Workflow giữ artifact 14 ngày; database và thư mục tmp được loại khỏi upload.

[Run metadata gốc](run.json) · [Job/step metadata gốc](jobs.json) · [Artifact metadata gốc](artifacts.json)

Workflow agent-e2e là workflow thủ công trên self-hosted runner, chưa được kích hoạt trong lượt CI này. Kết quả SUCCESS trên đây thuộc workflow System verification, không phải xác nhận UAT hoặc agent đã chạy trên GitHub.
