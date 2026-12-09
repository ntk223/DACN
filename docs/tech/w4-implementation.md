# W4 — Phục hồi, tự dọn và an toàn

Ngày triển khai: 02/12/2026. Phạm vi theo tuần 4 trong `../poc-plan.md`.

Kiểm chứng lại ngày 03/12/2026: [báo cáo kết quả và bằng chứng chạy thực tế](../reports/w4-verification-2026-12-03.md)
— 220 test passed, không skip; thêm 11 kịch bản qua server HTTP/MCP và Docker thật.

## 1. Hành vi đã triển khai

| Mảng | Hành vi | Mã nguồn |
| :--- | :--- | :--- |
| Phục hồi lúc boot | Kiểm kê provider trước khi nhận request; nhận nuôi RUNNING/PAUSED, phục hồi STARTING theo nhãn session; giữ revision, synced_sha256, watermark và thời hạn đã gia hạn | `manager/lifecycle.py`, `gateway/app.py` |
| Sandbox đã mất | Dọn volume còn lại, xóa con trỏ runtime và đưa phiên về STANDBY; chạy lại vô hại | `LifecycleMaintenance._reset`, `SystemStore.set_session_runtime` |
| Provider lỗi | List thất bại → boot thất bại; metadata từng sandbox không đọc được → giữ lại. Nhiều container cùng session hoặc nhãn không khớp → báo lỗi và giữ tài nguyên | `LifecycleMaintenance._inventory/recover` |
| TTL | Mỗi 30s; chỉ dọn RUNNING đã hết hạn theo DB, xác minh trạng thái thật, pull trước khi xóa. Pull lỗi/xung đột/xóa hàng loạt → giữ container/volume để xử lý | `LifecycleMaintenance.run` |
| Orphan | Mỗi 300s; chỉ dọn tài nguyên có tuổi ≥300s, nhãn session rõ ràng, không thuộc phiên STARTING/RUNNING/PAUSED. Quét riêng volume không còn container, cả sau khi crash giữa remove container và remove volume | `LifecycleMaintenance._orphans`, provider `list_workspace_volumes` |
| Bảo vệ thao tác đang chạy | Khóa riêng theo session cho start/stop/pause/resume/renew/command/sync; maintenance bỏ qua khóa bận. Khóa RLock theo workspace dùng chung giữa mọi VFS connection, giữ revision ổn định trong pull | `Manager.session_locked`, `VFS.exclusive` |
| Dừng phiên PAUSED | Resume tạm → pull → terminate; pull thất bại → pause lại và giữ volume. `force=true` thể hiện yêu cầu bỏ thay đổi | `Manager._do_stop` |
| Gia hạn bền vững | Ghi mốc tuyệt đối vào system DB trước, gán lại cache provider; boot khôi phục cache từ DB. Sandbox vô thời hạn giữ nguyên `NULL` khi renew | `Manager._do_renew`, provider `restore_expiry` |
| Sổ thao tác | Migration thêm `operations.session_id` giữ dữ liệu cũ; lưu kết quả/cảnh báo/lỗi chuẩn hóa. Boot đánh dấu thao tác cũ bị ngắt là failed; quá hạn 900s được đối soát, worker đang chạy không bị đánh dấu nhầm | `system/schema.py`, `SystemStore`, `Manager._op` |
| Xóa hàng loạt | Pull xóa >20 file **hoặc** >30% tổng file VFS → chặn trước mọi ghi nhận, trả `mass_delete_blocked` HTTP 409. Xác nhận gắn với sandbox ID + revision kho + inventory + danh sách xóa | `sync/workspace_sync.py` |
| Xác nhận trên UI/MCP | UI liệt kê file, Hủy hoặc Xác nhận; REST nhận query `confirm_deletions`, MCP nhận tham số cùng tên. Token cũ không áp dụng được nếu kho/sandbox đổi | `SyncPanel.tsx`, `sandboxApi.ts`, `mcp_server.py` |
| Ghi vết ba lớp | Bộ chặn lệnh ghi log; tool trả policy/warnings; operations lưu kết quả hoặc lỗi chứa policy. Xóa hàng loạt và xung đột sandbox_wins có cảnh báo/log tương ứng | `policy/command_policy.py`, `Manager._op`, `workspace_sync.pull` |
| Quota file lớn | Kiểm chứng bằng blob 33 MiB thật, ghi thêm vượt quota bị từ chối mà không tăng revision hay làm hỏng nội dung đã có | `tests/test_lifecycle_recovery.py` |
| Runner/shutdown | Runner gắn lifespan FastAPI, chạy việc đồng bộ trong worker thread; shutdown đánh thức khoảng đợi, chờ worker xong, đóng pool gRPC và system DB, giữ sandbox để boot sau nhận nuôi | `gateway/maintenance.py`, `gateway/app.py` |

## 2. Quyết định và giới hạn

- System DB là nguồn thời hạn có thẩm quyền; nhãn Docker không sửa được sau create nên chỉ dùng lúc khám phá tài nguyên, cache expiry được khôi phục khi boot.
- Thao tác shell bị ngắt **không tự replay**: không thể biết side effect đã xảy ra đến đâu. Phục hồi hạ tầng và để caller quyết định lệnh tiếp theo. Push/pull có thể gọi lại an toàn nhờ baseline và kiểm tra cùng SHA.
- TTL ưu tiên giữ dữ liệu: hết hạn nhưng pull chưa thành công thì chưa xóa container/volume. Log chỉ rõ nguyên nhân để người dùng pull/giải quyết xung đột hoặc force-stop có chủ ý.
- PAUSED được giữ ở cả TTL và quét orphan tự động. Tuổi/thời hạn thiếu hoặc sai định dạng được giữ lại.
- Chạy một tiến trình điều phối, không dùng nhiều Uvicorn worker cho cùng data directory. Khóa session/VFS là khóa trong tiến trình; SQLite bảo vệ transaction trên đĩa.
- FakeProvider lưu danh sách sandbox trong RAM; test restart Manager giữ cùng instance provider để mô phỏng hạ tầng còn sống. Kiểm chứng mất tiến trình thật dùng Docker.
- Nội dung pull vẫn buffer RAM theo thiết kế W3; cache npm/pip dùng chung là mục tùy chọn để giai đoạn sau.

## 3. Kiểm thử

Kết quả ngày 02/12/2026: **220 passed**, gồm 8 test Docker thật; Ruff sạch; frontend
`tsc --noEmit && vite build` thành công. Nhóm phục hồi/sync/an toàn: **62 passed**.
Ba cảnh báo deprecation đến từ pytest/AnyIO và tên API MCP client trong test cũ.

```bash
PYTHONPATH=src python -m pytest tests/ -q
ruff check src tests
cd web && npm run build
```

`make test-recovery` chạy nhóm phục hồi/sync/an toàn và Docker. Test Docker tự skip khi thiếu daemon hoặc image `sandbox-kit/sandbox:w2`; cần `make image` để kiểm chứng trên Docker thật.

Các tình huống gây lỗi có chủ đích:

1. Mất điện khi container đã tạo nhưng chưa ghi ID, sau ghi ID nhưng chưa ack seed, và trước ghi watermark: boot tìm lại container theo session, không seed đè volume.
2. Ngắt giữa Tx-A (ack trong DB dự án) và Tx-B (watermark hệ thống): boot giữ baseline; push kế tiếp sửa watermark, không gửi lại file đã xác nhận.
3. Ngắt sau khi pull ghi nội dung nhưng trước cập nhật baseline: pull lại chỉ đánh dấu synced, không tạo thêm revision.
4. `kill -9` tiến trình Manager thật trong lúc lệnh đang chạy ở Docker: Manager/Provider mới nhận nuôi container, file còn nguyên, không replay lệnh shell (file đếm thực thi vẫn chỉ chứa một lần).
5. Quét orphan trong lúc create đang giữ container chưa ghi ID: STARTING/khóa phiên bảo vệ container và volume.
6. Lỗi provider, metadata không đọc được, container trùng session, thời hạn sai/thiếu, PAUSED hoặc phiên đang bận: tài nguyên còn nguyên.
7. Ngưỡng xóa đúng 20 file/30% được phép; vượt một trong hai ngưỡng bị chặn trước mọi ghi nhận; token sau thay đổi inventory bị từ chối. REST/MCP dùng chung kế hoạch xác nhận.
8. Stop phiên PAUSED nhận file về trước khi xóa; pull lỗi sẽ pause lại. TTL pull lỗi cũng giữ nguyên container/volume.

## 4. Cấu hình

| Biến môi trường (tiền tố `SANDBOX_KIT_`) | Mặc định |
| :--- | :--- |
| `RECOVERY_ENABLED` | `true` |
| `CLEANUP_ENABLED` (TTL và staging) | `true` |
| `ORPHAN_CLEANUP_ENABLED` | `true` |
| `MAINTENANCE_INTERVAL_SECONDS` | `30` |
| `ORPHAN_INTERVAL_SECONDS` | `300` |
| `ORPHAN_MIN_AGE_SECONDS` | `300` |
| `OPERATION_STALE_SECONDS` | `900` |
| `PULL_DELETE_MAX_FILES` | `20` |
| `PULL_DELETE_MAX_PERCENT` | `30` |

Chế độ bộ chặn lệnh giữ cấu hình `POLICY_MODE` / `POLICY_LAYER2_MODE`: `audit` hoặc `enforce`. Chặn xóa hàng loạt luôn yêu cầu xác nhận khi vượt ngưỡng, độc lập với chế độ audit của shell.
