# Kịch bản kiểm thử backend/MCP

Cập nhật: **2026-12-15**. Nguồn chuẩn: [test-scenarios.json](test-scenarios.json).

## Phạm vi và cách đọc

- Luồng CI trên main: **Autotest → Integration test → MCP regression không LLM → OpenCode MCP testing → Specification-based agent regression → System quality gate**; hai job agent cần API key trong GitHub Secrets.
- PR/nhánh khác chạy ba tầng xác định và quality gate; workflow OpenCode MCP testing cũng hỗ trợ chạy thủ công trên main.
- Chưa kiểm thử giao diện; không yêu cầu click, nhập liệu hoặc xác nhận trên browser.
- MCP là kênh chức năng chính; upload/download lớn dùng HTTP. Verifier được đối chiếu DB/Docker/VFS.
- Build frontend là kiểm tra biên dịch; không tính thành kịch bản UI.
- Một kịch bản bên dưới có thể bao phủ nhiều pytest/parameter. Không cộng số nhóm thành số test case.
- Đã tự động hóa chỉ mô tả mã hiện có, không phải kết quả mới chạy ở lần sinh tài liệu này.

| Nhóm | Phạm vi | Số liệu tham chiếu |
| :--- | :--- | :--- |
| Autotest | Backend không cần Docker | 223 pytest |
| Integration test | Docker/MCP | 9 pytest |
| Workload trong Integration test | Express / Python API | 22 / 88 test ứng dụng |
| Agent E2E riêng | Một luồng Codex thật đã có | 12 điều kiện verifier |

[Mốc CI hai job đã thành công](https://github.com/ntk223/DACN/actions/runs/48352619115); commit `6a854f8`.
232 pytest nền tảng = 223 + 9. Không cộng 22/88 test ứng dụng hoặc 12 điều kiện agent vào số này.

## Chuẩn bị và bằng chứng chung

1. Cài môi trường khóa: `uv sync --frozen --extra test --extra docker`.
2. Autotest: `python scripts/verify.py --suite autotest`; Integration: `python scripts/verify.py --suite integration`.
3. Mỗi run dùng workspace/database/cổng riêng. Runner quản lý gateway và cleanup; thao tác lỗi chỉ tác động tài nguyên test.
4. Test bắt buộc fail/error/skip/thiếu minh chứng → job không đạt. HTTP lỗi đúng kỳ vọng vẫn là test PASS.
5. Giữ summary, JUnit, stdout/stderr và tool trace; metadata có commit, image ID và source hash.

## Danh mục

| Mã | Job | Kịch bản | Tự động hóa |
| :--- | :--- | :--- | :--- |
| AT-01 | Autotest | Khởi tạo database và journal idempotent | Đã có |
| AT-02 | Autotest | VFS: ghi, đọc, revision và lịch sử | Đã có |
| AT-03 | Autotest | Đường dẫn và quy tắc không lưu | Đã có |
| AT-04 | Autotest | Upload HTTP, blob và quota | Đã có |
| AT-05 | Autotest | Hợp đồng MCP và HTTP transport | Đã có |
| AT-06 | Autotest | Thực thi gRPC, output và timeout | Đã có |
| AT-07 | Autotest | Đẩy mã trước lệnh và nhận kết quả về kho | Đã có |
| AT-08 | Autotest | Xung đột và cửa sổ crash khi đồng bộ | Đã có |
| AT-09 | Autotest | Vòng đời và gia hạn với FakeProvider | Đã có |
| AT-10 | Autotest | Phục hồi metadata khi khởi động | Đã có |
| AT-11 | Autotest | TTL, PAUSED và phiên đang bận | Đã có |
| AT-12 | Autotest | Orphan và volume: không dọn nhầm | Đã có |
| AT-13 | Autotest | Stop an toàn, kể cả PAUSED | Đã có |
| AT-14 | Autotest | Chặn lệnh và xóa hàng loạt qua MCP/API | Đã có |
| AT-15 | Autotest | REST backend quản trị và worker lifecycle | Đã có |
| AT-16 | Autotest | Pipeline không báo xanh khi thiếu bằng chứng | Đã có |
| IT-01 | Integration test | MCP HTTP E2E xuyên suốt | Đã có |
| IT-02 | Integration test | Docker materialization và vòng đời | Đã có |
| IT-03 | Integration test | Thực thi trong container và timeout | Đã có |
| IT-04 | Integration test | Tự đẩy file mới/sửa/xóa trước command | Đã có |
| IT-05 | Integration test | Dọn orphan Docker theo yêu cầu | Đã có |
| IT-06 | Integration test | Restart Manager nhận lại Docker và expiry | Đã có |
| IT-07 | Integration test | SIGKILL giữa command: không mất hoặc replay dữ liệu | Đã có |
| IT-08 | Integration test | Prepare workspace loại bỏ file rác lần trước | Đã có |
| IT-09 | Integration test | Image thiếu trả lỗi rõ ràng | Đã có |
| IT-10 | Integration test | Ứng dụng Express: 22 test HTTP | Đã có |
| IT-11 | Integration test | Ứng dụng Python: 88 kịch bản, 275 HTTP request | Đã có |
| AG-01 | OpenCode MCP testing | Agent tự chạy, sửa mã và giữ kết quả | Đã có |
| AG-02 | OpenCode MCP testing | Agent kiểm tra hợp đồng và dữ liệu đầu vào sai | Đã có |
| AG-03 | OpenCode MCP testing | Agent kiểm tra xóa hàng loạt bằng token | Cần bổ sung |
| AG-04 | OpenCode MCP testing | Agent thao tác pause/resume/renew và stop lỗi | Đã có |
| AG-05 | OpenCode MCP testing | Agent tiếp tục sau khi gateway bị tắt | Cần bổ sung |
| AG-06 | OpenCode MCP testing | Agent kiểm tra tạo sửa xóa và đồng bộ hai chiều | Đã có |
| AG-07 | OpenCode MCP testing | Agent kiểm tra cô lập hai workspace | Đã có |
| AG-08 | OpenCode MCP testing | Agent kiểm tra command lỗi và timeout | Đã có |
| AG-09 | OpenCode MCP testing | Agent kiểm tra hai policy xung đột | Đã có |
| AT-17 | Autotest | Oracle theo mục tiêu, traceability và điều kiện CI | Đã có |
| AT-18 | Autotest | Bảo vệ pack độc lập và phân biệt mutant kill | Đã có |
| AG-10 | OpenCode MCP testing | Acceptance từ mục tiêu nghiệp vụ | Đã có |
| AG-11 | Specification-based regression | Spec-based và kiểm chứng bằng backend mutants | Đã có |
| AG-12 | OpenCode MCP testing | Minh chứng quality gate âm trên nhánh riêng | Đã có |
| AT-19 | Autotest | Oracle protocol và quality gate không báo xanh giả | Đã có |
| MCP-01 | MCP regression (no LLM) | Regression qua MCP thật không phụ thuộc LLM | Đã có |
| GATE-01 | System quality gate | Tổng hợp job bắt buộc theo event/ref | Đã có |
| AT-20 | Autotest | Nhật ký giám sát phản ánh đúng kết quả lệnh và không thay đổi dữ liệu | Đã có |

## Autotest

Quality/build + backend không cần Docker; có gRPC/HTTP nội bộ.

### AT-01 — Khởi tạo database và journal idempotent

**Trạng thái:** Đã có mã tự động hóa.

**Điều kiện:** Database riêng, chưa có dữ liệu.

**Bước chạy:**

1. Khởi tạo schema hai lần.
2. Tạo workspace/session; thử tham chiếu workspace không tồn tại.
3. Ghi lại thao tác với cùng request ID.

**Kỳ vọng:**

- Schema không bị tạo trùng hoặc mất dữ liệu.
- Foreign key được áp dụng.
- Request trùng không tạo thêm thao tác.

**Ánh xạ mã:**

- [tests/test_schemas.py](../../tests/test_schemas.py) — `test_workspace_db_init_idempotent`.
- [tests/test_schemas.py](../../tests/test_schemas.py) — `test_system_store_session_fk`.
- [tests/test_schemas.py](../../tests/test_schemas.py) — `test_operations_idempotent`.

**Minh chứng khi chạy:** `core/pytest.xml`.

### AT-02 — VFS: ghi, đọc, revision và lịch sử

**Trạng thái:** Đã có mã tự động hóa.

**Điều kiện:** Workspace VFS riêng; có file text và binary.

**Bước chạy:**

1. Ghi và đọc lại nội dung.
2. Ghi lại cùng SHA; sửa nội dung khác.
3. Sửa khớp mờ và xóa file.
4. Gây lỗi SQLite ở cuối transaction write/import/delete/sync-ack rồi thử lại.

**Kỳ vọng:**

- Byte/hash đúng.
- Ghi cùng SHA là no-op; thay đổi thật tăng revision.
- Fuzzy edit đúng; xóa để lại tombstone; lịch sử giới hạn 20 bản.
- Rollback toàn bộ nội dung/revision/history/tombstone/baseline; connection vẫn dùng được sau lỗi.

**Ánh xạ mã:**

- [tests/test_vfs_conformance.py](../../tests/test_vfs_conformance.py) — `test_write_read_roundtrip_text_and_binary`.
- [tests/test_vfs_conformance.py](../../tests/test_vfs_conformance.py) — `test_same_sha_write_is_noop`.
- [tests/test_vfs_conformance.py](../../tests/test_vfs_conformance.py) — `test_revision_bumps_per_change`.
- [tests/test_vfs_conformance.py](../../tests/test_vfs_conformance.py) — `test_edit_fuzzy_whitespace_and_indent`.
- [tests/test_vfs_conformance.py](../../tests/test_vfs_conformance.py) — `test_delete_flow_tombstone`.
- [tests/test_vfs_conformance.py](../../tests/test_vfs_conformance.py) — `test_revision_cap_20`.
- [tests/test_vfs_conformance.py](../../tests/test_vfs_conformance.py) — `test_database_failure_rolls_back_file_revision_history_and_sync`.

**Minh chứng khi chạy:** `core/pytest.xml`.

### AT-03 — Đường dẫn và quy tắc không lưu

**Trạng thái:** Đã có mã tự động hóa.

**Điều kiện:** Workspace VFS riêng.

**Bước chạy:**

1. Thử path traversal và các đường dẫn cần chuẩn hóa.
2. Ghi node_modules/cache/build và file source hợp lệ.

**Kỳ vọng:**

- Đường dẫn được chuẩn hóa, không thoát workspace.
- Dependency/cache/build bị từ chối; source hợp lệ được lưu.

**Ánh xạ mã:**

- [tests/test_vfs_conformance.py](../../tests/test_vfs_conformance.py) — `test_path_canonicalization_cases`.
- [tests/test_vfs_conformance.py](../../tests/test_vfs_conformance.py) — `test_path_nfc_normalized_in_db`.
- [tests/test_vfs_conformance.py](../../tests/test_vfs_conformance.py) — `test_dependency_and_build_paths_not_stored`.
- [tests/test_vfs_conformance.py](../../tests/test_vfs_conformance.py) — `test_source_paths_are_stored`.

**Minh chứng khi chạy:** `core/pytest.xml`.

### AT-04 — Upload HTTP, blob và quota

**Trạng thái:** Đã có mã tự động hóa.

**Điều kiện:** Gateway test và staging riêng; nội dung/hash kỳ vọng biết trước.

**Bước chạy:**

1. Upload theo chunk; thử thiếu chunk, SHA sai và retry.
2. Upload file 33 MiB, download và so hash.
3. Ghi vượt quota rồi đọc lại dữ liệu cũ.
4. Import blob lặp, thay nội dung và thử size sai; kiểm tra dedupe, lịch sử và dữ liệu giữ nguyên khi từ chối.

**Kỳ vọng:**

- Chỉ complete khi đủ chunk/hash đúng.
- File lớn lưu blob; download khớp byte/hash.
- Vượt quota bị từ chối, file và revision cũ không hỏng.

**Ánh xạ mã:**

- [tests/test_upload.py](../../tests/test_upload.py) — `test_upload_small_3_chunks_storage_vfs`.
- [tests/test_upload.py](../../tests/test_upload.py) — `test_upload_large_33mb_storage_blob_and_download_stream`.
- [tests/test_upload.py](../../tests/test_upload.py) — `test_complete_with_missing_middle_chunk_400`.
- [tests/test_upload.py](../../tests/test_upload.py) — `test_complete_wrong_total_sha_409_keeps_staging_then_retry`.
- [tests/test_upload.py](../../tests/test_upload.py) — `test_quota_exceeded_413`.
- [tests/test_lifecycle_recovery.py](../../tests/test_lifecycle_recovery.py) — `test_large_blob_quota_failure_keeps_existing_content_and_revision`.
- [tests/test_vfs_conformance.py](../../tests/test_vfs_conformance.py) — `test_import_blob_roundtrip_and_missing_sidecar`.

**Minh chứng khi chạy:** `core/pytest.xml`.

### AT-05 — Hợp đồng MCP và HTTP transport

**Trạng thái:** Đã có mã tự động hóa.

**Điều kiện:** Gateway/FakeProvider test, MCP client SDK thật cho case transport.

**Bước chạy:**

1. Initialize, list tools và tạo workspace.
2. Ghi/đọc/sửa/xóa file qua tool.
3. Thử session sai và conflict_policy không hợp lệ.

**Kỳ vọng:**

- MCP HTTP thật hoạt động; payload đúng schema.
- File roundtrip đúng.
- Lỗi chuẩn hóa, không traceback ra client.

**Ánh xạ mã:**

- [tests/test_gateway_e2e.py](../../tests/test_gateway_e2e.py) — `test_mcp_transport_over_real_http`.
- [tests/test_gateway_e2e.py](../../tests/test_gateway_e2e.py) — `test_tool_file_lifecycle_with_fuzzy_and_ignore`.
- [tests/test_gateway_e2e.py](../../tests/test_gateway_e2e.py) — `test_workspace_create_policy_invalid`.
- [tests/test_gateway_e2e.py](../../tests/test_gateway_e2e.py) — `test_health`.

**Minh chứng khi chạy:** `core/pytest.xml`.

### AT-06 — Thực thi gRPC, output và timeout

**Trạng thái:** Đã có mã tự động hóa.

**Điều kiện:** Trình thực thi gRPC local và FakeProvider theo fixture; không yêu cầu Docker.

**Bước chạy:**

1. Chạy lệnh có stdout/stderr và exit code khác 0.
2. Nhận output theo dòng; thử cwd/env/path escape.
3. Chạy quá timeout, thử output vượt giới hạn.
4. Mô phỏng mất kết nối trước/sau output, quá hạn RPC và luồng đóng thiếu exit.
5. Hủy RPC khi lệnh đang chạy; timeout sau khi chương trình đã đóng stdout/stderr.

**Kỳ vọng:**

- Đúng exit code/output.
- Cwd/env áp dụng đúng, path escape bị chặn.
- Timeout dừng cả process group; output cap giữ tail và đánh dấu truncated.
- Chỉ retry tối đa một lần trước output; không replay khi đã nhận output và không báo thành công nếu thiếu exit.
- Hủy RPC dừng tiến trình con, agent về idle và chạy tiếp được; đóng pipe không vô hiệu timeout.

**Ánh xạ mã:**

- [tests/test_exec_agent.py](../../tests/test_exec_agent.py) — `test_exit_code_stdout_stderr`.
- [tests/test_exec_agent.py](../../tests/test_exec_agent.py) — `test_output_streams_while_running`.
- [tests/test_exec_agent.py](../../tests/test_exec_agent.py) — `test_cwd_env_and_escape`.
- [tests/test_exec_agent.py](../../tests/test_exec_agent.py) — `test_timeout_kills_whole_process_group`.
- [tests/test_exec_agent.py](../../tests/test_exec_agent.py) — `test_output_cap_keeps_tail`.
- [tests/test_exec_agent.py](../../tests/test_exec_agent.py) — `test_mcp_command_run_streams_log_notifications`.
- [tests/test_exec_agent.py](../../tests/test_exec_agent.py) — `test_exec_retry_only_before_output_and_at_most_once`.
- [tests/test_exec_agent.py](../../tests/test_exec_agent.py) — `test_exec_stream_without_exit_is_not_reported_success`.
- [tests/test_exec_agent.py](../../tests/test_exec_agent.py) — `test_file_rpc_disconnect_reports_transport_error`.
- [tests/test_exec_agent.py](../../tests/test_exec_agent.py) — `test_cancelled_rpc_stops_command_and_returns_agent_to_idle`.

**Minh chứng khi chạy:** `core/pytest.xml`.

### AT-07 — Đẩy mã trước lệnh và nhận kết quả về kho

**Trạng thái:** Đã có mã tự động hóa.

**Điều kiện:** Manager/FakeProvider và gRPC local hoặc stub theo fixture.

**Bước chạy:**

1. Ghi file vào VFS sau start rồi chạy lệnh.
2. Gây lỗi push, sau đó retry.
3. Pull file mới/sửa/xóa; pull lặp và xem drift.
4. Gửi stream thiếu FileEnd/sai kích thước; pull thiếu file, lỗi đọc hoặc sai SHA.

**Kỳ vọng:**

- Lệnh đọc được mã mới.
- Push lỗi thì lệnh không chạy; lần sau tự phục hồi.
- Pull đúng dữ liệu/tombstone, không ping-pong hoặc tăng revision vô ích.
- Không thay file cũ bằng dữ liệu chưa hoàn chỉnh; giữ nội dung/revision/baseline khi pull lỗi, retry phục hồi đúng.

**Ánh xạ mã:**

- [tests/test_sync_push.py](../../tests/test_sync_push.py) — `test_gate_write_after_start_reaches_sandbox`.
- [tests/test_sync_push.py](../../tests/test_sync_push.py) — `test_failed_push_blocks_command_and_retries`.
- [tests/test_sync_push.py](../../tests/test_sync_push.py) — `test_pull_imports_new_agent_file`.
- [tests/test_sync_push.py](../../tests/test_sync_push.py) — `test_pull_takes_sandbox_only_edit`.
- [tests/test_sync_push.py](../../tests/test_sync_push.py) — `test_pull_tombstone_origin_sandbox_when_sandbox_loses_pushed_file`.
- [tests/test_sync_push.py](../../tests/test_sync_push.py) — `test_pull_does_not_retrigger_push_candidates`.
- [tests/test_sync_push.py](../../tests/test_sync_push.py) — `test_full_resync_and_compare_detects_drift`.
- [tests/test_sync_push.py](../../tests/test_sync_push.py) — `test_sync_rejects_incomplete_file_without_replacing_existing_content`.
- [tests/test_sync_push.py](../../tests/test_sync_push.py) — `test_pull_failure_preserves_vfs_content_revision_and_baseline`.

**Minh chứng khi chạy:** `core/pytest.xml`.

### AT-08 — Xung đột và cửa sổ crash khi đồng bộ

**Trạng thái:** Đã có mã tự động hóa.

**Điều kiện:** Hai bản file cùng baseline; chạy riêng policy error và sandbox_wins.

**Bước chạy:**

1. Sửa cùng file ở VFS và sandbox rồi push/pull.
2. Thử delete-vs-modify.
3. Chèn lỗi giữa project ACK và system watermark; sau khi pull ghi file nhưng chưa baseline.

**Kỳ vọng:**

- Policy error giữ dữ liệu và không áp dụng dở dang.
- Sandbox_wins nhận đúng bản và cảnh báo.
- Khởi động lại không nhân đôi revision hoặc replay thay đổi.

**Ánh xạ mã:**

- [tests/test_sync_push.py](../../tests/test_sync_push.py) — `test_pull_error_policy_blocks_everything_on_modify_vs_modify`.
- [tests/test_sync_push.py](../../tests/test_sync_push.py) — `test_pull_sandbox_wins_overwrites_vfs_on_modify_vs_modify`.
- [tests/test_sync_push.py](../../tests/test_sync_push.py) — `test_pull_delete_vs_modify`.
- [tests/test_sync_push.py](../../tests/test_sync_push.py) — `test_push_guard_error_policy_blocks_all_sends`.
- [tests/test_sync_push.py](../../tests/test_sync_push.py) — `test_restart_between_project_ack_and_system_watermark_is_idempotent`.
- [tests/test_lifecycle_recovery.py](../../tests/test_lifecycle_recovery.py) — `test_restart_after_pull_write_before_baseline_does_not_duplicate_revision`.

**Minh chứng khi chạy:** `core/pytest.xml`.

### AT-09 — Vòng đời và gia hạn với FakeProvider

**Trạng thái:** Đã có mã tự động hóa.

**Điều kiện:** Session STANDBY; FakeProvider test.

**Bước chạy:**

1. Start → pause → resume → renew → stop.
2. Gia hạn phiên không hết hạn; stop lại.
3. Thử lifecycle với session không tồn tại hoặc STANDBY và TTL không hợp lệ.

**Kỳ vọng:**

- Trạng thái hợp lệ; expiry gia hạn đúng.
- Không biến phiên unlimited thành có hạn.
- Terminate idempotent, dọn đúng tài nguyên test.
- Lỗi đúng mã, không tạo tài nguyên hoặc đổi runtime do đầu vào sai.

**Ánh xạ mã:**

- [tests/test_gateway_e2e.py](../../tests/test_gateway_e2e.py) — `test_tool_sandbox_lifecycle`.
- [tests/test_providers_fake.py](../../tests/test_providers_fake.py) — `test_create_then_list_and_state`.
- [tests/test_providers_fake.py](../../tests/test_providers_fake.py) — `test_renew_extends_expiry`.
- [tests/test_providers_fake.py](../../tests/test_providers_fake.py) — `test_terminate_removes_and_is_idempotent`.
- [tests/test_lifecycle_recovery.py](../../tests/test_lifecycle_recovery.py) — `test_renew_unlimited_sandbox_keeps_unlimited_expiry`.
- [tests/test_lifecycle_recovery.py](../../tests/test_lifecycle_recovery.py) — `test_unknown_session_lifecycle_actions_do_not_create_resources`.

**Minh chứng khi chạy:** `core/pytest.xml`.

### AT-10 — Phục hồi metadata khi khởi động

**Trạng thái:** Đã có mã tự động hóa.

**Điều kiện:** DB/provider giả lập có phiên RUNNING/PAUSED/STARTING và trạng thái lỗi.

**Bước chạy:**

1. Restart Manager; đối chiếu inventory.
2. Chèn crash trước/sau khi ghi sandbox ID hoặc watermark.
3. Thử provider mất kết nối và sandbox thực sự mất.
4. Đối chiếu nhãn ownership sai, trạng thái chưa xác định và stopped; gây lỗi terminate rồi retry, hoặc tắt recovery.
5. Gây lỗi prepare/create khi khởi động với file blob; retry và đối chiếu metadata, staging, nội dung.
6. Cho recovery/maintenance gặp operation cũ đang còn worker và operation đã bị bỏ lại.

**Kỳ vọng:**

- Nhận lại sandbox đúng, giữ baseline/revision/expiry.
- Tìm STARTING qua nhãn session.
- Không coi provider outage là sandbox mất; chỉ reset khi có bằng chứng.
- Không reset tài nguyên chưa rõ ownership/trạng thái; terminate lỗi giữ phiên để retry; tắt recovery không gọi provider.
- Start lỗi trở về STANDBY, giữ source, dọn staging/volume thử; retry thành công.
- Chỉ kết thúc operation bị bỏ lại; không đánh dấu lỗi worker đang chạy và không replay shell.

**Ánh xạ mã:**

- [tests/test_lifecycle_recovery.py](../../tests/test_lifecycle_recovery.py) — `test_restart_adopts_preserves_baseline_revision_and_renewal`.
- [tests/test_lifecycle_recovery.py](../../tests/test_lifecycle_recovery.py) — `test_crash_during_start_recovers_container_by_session_label`.
- [tests/test_lifecycle_recovery.py](../../tests/test_lifecycle_recovery.py) — `test_missing_container_resets_session_and_removes_abandoned_volume`.
- [tests/test_lifecycle_recovery.py](../../tests/test_lifecycle_recovery.py) — `test_provider_outage_is_not_treated_as_missing_sandbox`.
- [tests/test_lifecycle_recovery.py](../../tests/test_lifecycle_recovery.py) — `test_ambiguous_or_unreadable_inventory_preserves_resources`.
- [tests/test_lifecycle_recovery.py](../../tests/test_lifecycle_recovery.py) — `test_recovery_requires_confirmed_ownership_and_state`.
- [tests/test_lifecycle_recovery.py](../../tests/test_lifecycle_recovery.py) — `test_disabled_recovery_does_not_contact_provider_or_change_session`.
- [tests/test_lifecycle_recovery.py](../../tests/test_lifecycle_recovery.py) — `test_failed_recovery_termination_retains_session_for_retry`.
- [tests/test_lifecycle_recovery.py](../../tests/test_lifecycle_recovery.py) — `test_start_failure_rolls_back_runtime_and_can_retry_materialized_blob`.
- [tests/test_lifecycle_recovery.py](../../tests/test_lifecycle_recovery.py) — `test_maintenance_reaps_abandoned_operations_but_protects_active_worker`.

**Minh chứng khi chạy:** `core/pytest.xml`.

### AT-11 — TTL, PAUSED và phiên đang bận

**Trạng thái:** Đã có mã tự động hóa.

**Điều kiện:** Expiry/clock kiểm soát được; FakeProvider, pull stub.

**Bước chạy:**

1. Chạy maintenance với RUNNING đã hết hạn.
2. Thử PAUSED, lock bận, expiry thiếu/sai và pull lỗi.

**Kỳ vọng:**

- Pull thành công trước khi dọn.
- Không dọn PAUSED/busy/expiry không chắc chắn.
- Pull lỗi giữ container/volume.

**Ánh xạ mã:**

- [tests/test_lifecycle_recovery.py](../../tests/test_lifecycle_recovery.py) — `test_ttl_pulls_before_cleanup_and_repeated_cycle_is_safe`.
- [tests/test_lifecycle_recovery.py](../../tests/test_lifecycle_recovery.py) — `test_paused_sandbox_survives_ttl_and_recovery`.
- [tests/test_lifecycle_recovery.py](../../tests/test_lifecycle_recovery.py) — `test_command_lock_defers_ttl_cleanup`.
- [tests/test_lifecycle_recovery.py](../../tests/test_lifecycle_recovery.py) — `test_invalid_or_missing_expiry_never_triggers_cleanup`.
- [tests/test_lifecycle_recovery.py](../../tests/test_lifecycle_recovery.py) — `test_ttl_with_pull_failure_keeps_sandbox_and_volume`.

**Minh chứng khi chạy:** `core/pytest.xml`.

### AT-12 — Orphan và volume: không dọn nhầm

**Trạng thái:** Đã có mã tự động hóa.

**Điều kiện:** Tài nguyên test có tuổi và ownership kiểm soát được trong FakeProvider.

**Bước chạy:**

1. Quét orphan già/trẻ, STARTING/PAUSED và tài nguyên không rõ tuổi.
2. Tắt công tắc cleanup; thử orphan volume riêng.
3. Gây cleanup đúng lúc container được tạo nhưng chưa ghi ID.
4. Thử nhãn provider sai nhưng DB còn trỏ vào sandbox; gây lỗi dọn container/volume rồi thử lại.

**Kỳ vọng:**

- Chỉ dọn tài nguyên đủ tuổi và không được phiên đang dùng bảo vệ.
- Tôn trọng công tắc.
- Giữ container/volume trong cửa sổ tạo chưa hoàn tất.
- Bảo vệ con trỏ DB đang hoạt động; báo lỗi provider và giữ tài nguyên cho lần retry.

**Ánh xạ mã:**

- [tests/test_lifecycle_recovery.py](../../tests/test_lifecycle_recovery.py) — `test_orphan_age_starting_paused_and_switches`.
- [tests/test_lifecycle_recovery.py](../../tests/test_lifecycle_recovery.py) — `test_orphan_volume_cleanup_is_separate_from_active_volume`.
- [tests/test_lifecycle_recovery.py](../../tests/test_lifecycle_recovery.py) — `test_cleanup_during_container_creation_protects_unrecorded_id`.
- [tests/test_lifecycle_recovery.py](../../tests/test_lifecycle_recovery.py) — `test_orphan_cleanup_protects_active_db_pointer_with_wrong_provider_label`.
- [tests/test_lifecycle_recovery.py](../../tests/test_lifecycle_recovery.py) — `test_orphan_cleanup_failure_is_reported_and_can_be_retried`.

**Minh chứng khi chạy:** `core/pytest.xml`.

### AT-13 — Stop an toàn, kể cả PAUSED

**Trạng thái:** Đã có mã tự động hóa.

**Điều kiện:** Sandbox có file chưa pull; fixture chủ động tạo lỗi pull.

**Bước chạy:**

1. Stop RUNNING và PAUSED với force=false.
2. Thử pull lỗi; kiểm tra pause lại và volume.
3. Thử force qua API trong fixture riêng.

**Kỳ vọng:**

- Nhận file trước terminate.
- Pull lỗi thì giữ tài nguyên; phiên PAUSED được pause lại.
- Force chỉ áp dụng khi được yêu cầu tường minh.

**Ánh xạ mã:**

- [tests/test_gateway_e2e.py](../../tests/test_gateway_e2e.py) — `test_sandbox_stop_blocks_on_pull_failure`.
- [tests/test_gateway_e2e.py](../../tests/test_gateway_e2e.py) — `test_sandbox_stop_pulls_before_terminate`.
- [tests/test_lifecycle_recovery.py](../../tests/test_lifecycle_recovery.py) — `test_paused_stop_resumes_pulls_and_stops`.
- [tests/test_lifecycle_recovery.py](../../tests/test_lifecycle_recovery.py) — `test_paused_stop_failure_repauses_and_preserves_volume`.
- [tests/test_sandbox_admin.py](../../tests/test_sandbox_admin.py) — `test_stop_endpoint_force_param`.

**Minh chứng khi chạy:** `core/pytest.xml`.

### AT-14 — Chặn lệnh và xóa hàng loạt qua MCP/API

**Trạng thái:** Đã có mã tự động hóa.

**Điều kiện:** Policy enforce; file dùng cho thử nghiệm xóa là disposable.

**Bước chạy:**

1. Kiểm tra nhận diện lệnh; thử lệnh bị chặn trong fixture.
2. Pull xóa 2/5 file không token; thử token cũ sau đổi inventory; thử token đúng.
3. Kiểm tra biên 30%, hơn 30%, 20 file và hơn 20 file.

**Kỳ vọng:**

- command_blocked, lệnh không thực thi, journal/log ghi lỗi.
- mass_delete_blocked trước khi thay VFS; token cũ không dùng được.
- Token đúng áp dụng đúng danh sách và có cảnh báo; REST/MCP cùng snapshot.

**Ánh xạ mã:**

- [tests/test_command_policy.py](../../tests/test_command_policy.py) — `test_layer1_destructive`.
- [tests/test_command_policy.py](../../tests/test_command_policy.py) — `test_layer2_shell_writes`.
- [tests/test_command_policy.py](../../tests/test_command_policy.py) — `test_ordinary_commands_not_flagged`.
- [tests/test_command_policy.py](../../tests/test_command_policy.py) — `test_modes`.
- [tests/test_lifecycle_recovery.py](../../tests/test_lifecycle_recovery.py) — `test_enforce_policy_records_error_response_journal_and_log`.
- [tests/test_lifecycle_recovery.py](../../tests/test_lifecycle_recovery.py) — `test_mass_delete_blocks_all_changes_confirmation_is_snapshot_bound`.
- [tests/test_lifecycle_recovery.py](../../tests/test_lifecycle_recovery.py) — `test_mass_delete_strict_thresholds`.
- [tests/test_maintenance_gateway.py](../../tests/test_maintenance_gateway.py) — `test_mass_delete_rest_and_mcp_confirmation_share_snapshot`.

**Minh chứng khi chạy:** `core/pytest.xml`.

### AT-15 — REST backend quản trị và worker lifecycle

**Trạng thái:** Đã có mã tự động hóa.

**Điều kiện:** HTTP TestClient với provider test; không mở browser.

**Bước chạy:**

1. Gọi API workspace, file, lịch sử, lifecycle và sync.
2. Thử workspace/session sai.
3. Khởi động/tắt app và worker; migration DB cũ.
4. Kiểm tra env rỗng/sai định dạng, override hợp lệ, cache cấu hình và các ngưỡng không hợp lệ.

**Kỳ vọng:**

- HTTP status/payload đúng; API đi qua core guards.
- Recovery chạy trước khi phục vụ; worker dừng hợp tác.
- Migration không mất operation cũ.
- Fallback scalar đúng mặc định; cache chỉ đổi sau clear; từ chối mode/provider/ngưỡng không hợp lệ.

**Ánh xạ mã:**

- [tests/test_admin_vfs.py](../../tests/test_admin_vfs.py) — `test_overview_and_detail`.
- [tests/test_admin_vfs.py](../../tests/test_admin_vfs.py) — `test_write_read_history_restore`.
- [tests/test_admin_vfs.py](../../tests/test_admin_vfs.py) — `test_write_guards_go_through_core`.
- [tests/test_sandbox_admin.py](../../tests/test_sandbox_admin.py) — `test_lifecycle_actions_and_overview`.
- [tests/test_sandbox_admin.py](../../tests/test_sandbox_admin.py) — `test_pull_endpoint`.
- [tests/test_maintenance_gateway.py](../../tests/test_maintenance_gateway.py) — `test_lifespan_recovers_before_serving_and_stops_worker`.
- [tests/test_maintenance_gateway.py](../../tests/test_maintenance_gateway.py) — `test_runner_retries_failure_and_stop_wakes_sleep`.
- [tests/test_lifecycle_recovery.py](../../tests/test_lifecycle_recovery.py) — `test_schema_migrates_existing_operation_rows_without_loss`.
- [tests/test_sandbox_admin.py](../../tests/test_sandbox_admin.py) — `test_provider_setting_validation`.
- [tests/test_sandbox_admin.py](../../tests/test_sandbox_admin.py) — `test_environment_configuration_defaults_overrides_and_cache`.

**Minh chứng khi chạy:** `core/pytest.xml`.

### AT-16 — Pipeline không báo xanh khi thiếu bằng chứng

**Trạng thái:** Đã có mã tự động hóa.

**Điều kiện:** JUnit/JSON fixture và tiến trình con có lỗi/skip chủ đích.

**Bước chạy:**

1. Đọc report fail/error/skip/rỗng/thiếu test/trùng case và workload khai PASS sai.
2. Chạy lệnh exit 7 và pytest có skip.
3. Đọc workflow: Autotest → Integration → Agent trên main; PR không chạy agent. Kiểm tra audit relay và agent outcome lỗi không tạo PASS.

**Kỳ vọng:**

- Report không đạt; bước phụ thuộc không chạy.
- Pytest skip trong strict mode trả exit 1.
- Autotest → Integration test, upload artifact kể cả lỗi.

**Ánh xạ mã:**

- [tests/test_pipeline.py](../../tests/test_pipeline.py) — `test_junit_rejects_incomplete_evidence`.
- [tests/test_pipeline.py](../../tests/test_pipeline.py) — `test_workload_rejects_false_pass`.
- [tests/test_pipeline.py](../../tests/test_pipeline.py) — `test_command_failure_is_preserved_and_blocks_next_stage`.
- [tests/test_pipeline.py](../../tests/test_pipeline.py) — `test_strict_hook_changes_skipped_success_to_failure`.
- [tests/test_pipeline.py](../../tests/test_pipeline.py) — `test_summary_keeps_application_and_platform_counts_separate`.
- [tests/test_pipeline.py](../../tests/test_pipeline.py) — `test_workflows_upload_logs_even_on_failure`.
- [tests/test_agent_ci.py](../../tests/test_agent_ci.py) — `test_relay_records_actual_response_and_failures`.
- [tests/test_agent_ci.py](../../tests/test_agent_ci.py) — `test_relay_blocks_tools_outside_allowlist`.
- [tests/test_agent_ci.py](../../tests/test_agent_ci.py) — `test_relay_records_interrupted_call_as_error`.
- [tests/test_agent_ci.py](../../tests/test_agent_ci.py) — `test_finalizer_requires_successful_agent_and_checks_before_cleanup`.
- [tests/test_agent_ci.py](../../tests/test_agent_ci.py) — `test_finalizer_rejects_missing_evidence_without_docker`.
- [tests/test_agent_ci.py](../../tests/test_agent_ci.py) — `test_gateway_cleanup_refuses_reused_pid`.
- [tests/test_agent_ci.py](../../tests/test_agent_ci.py) — `test_action_mcp_config_is_valid_toml_and_has_no_credentials`.
- [tests/test_agent_ci.py](../../tests/test_agent_ci.py) — `test_verifier_keeps_checking_after_failed_command_with_empty_stdout`.
- [tests/test_agent_ci.py](../../tests/test_agent_ci.py) — `test_opencode_only_reuses_credential_for_matching_gateway`.
- [tests/test_agent_ci.py](../../tests/test_agent_ci.py) — `test_opencode_redacts_key_from_captured_logs`.
- [tests/test_mcp_testing.py](../../tests/test_mcp_testing.py) — `test_actual_tool_evidence_and_dynamic_id_binding_pass`.
- [tests/test_mcp_testing.py](../../tests/test_mcp_testing.py) — `test_model_pass_claim_cannot_override_bad_tool_evidence`.
- [tests/test_mcp_testing.py](../../tests/test_mcp_testing.py) — `test_single_fenced_json_is_parsed_but_not_arbitrary_prose`.
- [tests/test_mcp_testing.py](../../tests/test_mcp_testing.py) — `test_incomplete_conflicting_and_malformed_events_fail_closed`.
- [tests/test_mcp_testing.py](../../tests/test_mcp_testing.py) — `test_identical_duplicate_events_are_not_counted_as_extra_calls`.
- [tests/test_mcp_testing.py](../../tests/test_mcp_testing.py) — `test_expected_mcp_error_is_checked_by_code`.
- [tests/test_mcp_testing.py](../../tests/test_mcp_testing.py) — `test_json_numbers_booleans_and_run_ids_are_not_interchangeable`.
- [tests/test_mcp_testing.py](../../tests/test_mcp_testing.py) — `test_production_unapproved_and_credential_urls_are_rejected`.
- [tests/test_mcp_testing.py](../../tests/test_mcp_testing.py) — `test_allowlist_is_derived_from_scenario_without_copying_tool_definitions`.
- [tests/test_mcp_testing.py](../../tests/test_mcp_testing.py) — `test_missing_configuration_returns_two_and_generates_error_reports`.
- [tests/test_mcp_testing.py](../../tests/test_mcp_testing.py) — `test_report_redacts_credentials_and_preserves_junit_failure_skip_counts`.
- [tests/test_mcp_testing.py](../../tests/test_mcp_testing.py) — `test_model_step_budget_interrupts_a_run_and_saves_events`.
- [tests/test_mcp_testing.py](../../tests/test_mcp_testing.py) — `test_quality_gate_exit_codes_cannot_hide_empty_missing_or_infrastructure_cases`.
- [tests/test_mcp_testing.py](../../tests/test_mcp_testing.py) — `test_llm_auth_failure_is_not_misclassified_as_mcp_auth_rejection`.
- [tests/test_mcp_testing.py](../../tests/test_mcp_testing.py) — `test_cleanup_only_stops_observed_owned_sessions_and_does_not_repeat_stop`.

**Minh chứng khi chạy:** `core/pytest.xml`.

### AT-17 — Oracle theo mục tiêu, traceability và điều kiện CI

**Trạng thái:** Đã có mã tự động hóa.

**Điều kiện:** Môi trường test riêng, bộ yêu cầu và oracle được version hóa.

**Bước chạy:**

1. Chạy các biến thể plan hợp lệ và trace bị sai output/session/causal order.
2. Kiểm tra required test FAIL chặn gate, auth SKIPPED không thành coverage.
3. Kiểm tra task fixed có số lời gọi và bước kết thúc; replay AUTO_009 gốc có command thừa vẫn FAIL.

**Kỳ vọng:**

- Chấp nhận edit hoặc rewrite và thao tác quan sát hợp lệ.
- Phát hiện kết quả sai, file giả, thiếu stop/persistence và truy cập sai session.
- Chỉ làm rõ cách giao nhiệm vụ; oracle vẫn chặn tool thừa và không đưa scripted plan vào goal acceptance.

**Ánh xạ mã:**

- [tests/test_goal_acceptance.py](../../tests/test_goal_acceptance.py) — `test_valid_business_plans_are_not_forced_to_one_tool_sequence`.
- [tests/test_goal_acceptance.py](../../tests/test_goal_acceptance.py) — `test_goal_oracle_rejects_false_pass_claims_and_bad_outcomes`.
- [tests/test_goal_acceptance.py](../../tests/test_goal_acceptance.py) — `test_program_goal_checks_real_commands_sync_and_persistence`.
- [tests/test_goal_acceptance.py](../../tests/test_goal_acceptance.py) — `test_isolation_goal_accepts_independent_read_order_and_detects_crosstalk`.
- [tests/test_goal_acceptance.py](../../tests/test_goal_acceptance.py) — `test_traceability_does_not_turn_skipped_auth_or_unselected_cases_green`.
- [tests/test_goal_acceptance.py](../../tests/test_goal_acceptance.py) — `test_ci_runs_spec_after_agent_and_negative_proof_is_isolated`.
- [tests/test_mcp_testing.py](../../tests/test_mcp_testing.py) — `test_fixed_tasks_have_terminal_boundary_without_response_oracles`.
- [tests/test_mcp_testing.py](../../tests/test_mcp_testing.py) — `test_auto009_ci_extra_command_still_fails_without_weakening_oracle`.
- [mcp-testing/scripts/validate_goals.py](../../mcp-testing/scripts/validate_goals.py) — `validate_goal`.
- [mcp-testing/scripts/traceability.py](../../mcp-testing/scripts/traceability.py) — `write_traceability`.

**Minh chứng khi chạy:** `artifacts/<suite>/report.json, junit.xml, traceability.md và native tool events; kết quả chạy báo riêng`.

### AT-18 — Bảo vệ pack độc lập và phân biệt mutant kill

**Trạng thái:** Đã có mã tự động hóa.

**Điều kiện:** Môi trường test riêng, bộ yêu cầu và oracle được version hóa.

**Bước chạy:**

1. Xác minh schema, coverage, hash và recompile pack.
2. Thử thay expected rồi rehash; thử dùng lỗi agent/provider làm mutant kill.

**Kỳ vọng:**

- Expected không được học từ SUT hoặc sửa sau chạy.
- Lỗi agent/provider/cleanup không được tính là phát hiện lỗi backend.

**Ánh xạ mã:**

- [tests/test_spec_based.py](../../tests/test_spec_based.py) — `test_frozen_expected_cannot_be_weakened_even_if_file_hash_is_updated`.
- [tests/test_spec_based.py](../../tests/test_spec_based.py) — `test_only_real_mcp_output_failures_count_as_backend_mutant_kills`.
- [tests/test_spec_based.py](../../tests/test_spec_based.py) — `test_timeout_command_delivery_preserves_nested_quotes_without_exposing_expected_outputs`.
- [tests/test_spec_based.py](../../tests/test_spec_based.py) — `test_command_delivery_does_not_add_a_scripted_plan_to_agent_goals`.
- [mcp-testing/scripts/spec_suite.py](../../mcp-testing/scripts/spec_suite.py) — `verify_pack`.

**Minh chứng khi chạy:** `artifacts/<suite>/report.json, junit.xml, traceability.md và native tool events; kết quả chạy báo riêng`.

### AT-19 — Oracle protocol và quality gate không báo xanh giả

**Trạng thái:** Đã có mã tự động hóa.

**Điều kiện:** Fixture tổng hợp, không cần LLM/Docker.

**Bước chạy:**

1. Đối chiếu decoder lỗi native, fixture input và chọn đúng 14 ca scripted.
2. Thiếu target phải ERROR/exit 2; kiểm tra main/PR/branch và trạng thái job thiếu, skip, cancel, fail.

**Kỳ vọng:**

- Không tạo giả agent events; không đổi expected khi chuyển input thành fixture.
- Chỉ cho qua đúng tập job đã chọn; protocol job không nhận LLM secret.

**Ánh xạ mã:**

- [tests/test_mcp_protocol_regression.py](../../tests/test_mcp_protocol_regression.py) — `test_protocol_selection_reuses_frozen_expected_values_without_agent_goals`.
- [tests/test_mcp_protocol_regression.py](../../tests/test_mcp_protocol_regression.py) — `test_protocol_payload_keeps_native_validation_errors_and_structured_business_errors`.
- [tests/test_mcp_protocol_regression.py](../../tests/test_mcp_protocol_regression.py) — `test_input_matchers_become_concrete_fixtures_without_changing_the_oracle`.
- [tests/test_mcp_protocol_regression.py](../../tests/test_mcp_protocol_regression.py) — `test_protocol_missing_target_produces_error_evidence_without_requiring_an_llm`.
- [tests/test_mcp_protocol_regression.py](../../tests/test_mcp_protocol_regression.py) — `test_system_gate_requires_selected_jobs_and_only_allows_intended_agent_skips`.
- [tests/test_mcp_protocol_regression.py](../../tests/test_mcp_protocol_regression.py) — `test_protocol_job_has_no_llm_secrets_and_always_cleans_up`.
- [scripts/ci_quality_gate.py](../../scripts/ci_quality_gate.py) — `evaluate`.

**Minh chứng khi chạy:** `artifacts/autotest/core/pytest.xml`.

### AT-20 — Nhật ký giám sát phản ánh đúng kết quả lệnh và không thay đổi dữ liệu

**Trạng thái:** Đã có mã tự động hóa.

**Điều kiện:** TestClient với DB riêng, FakeProvider; không cần trình duyệt.

**Bước chạy:**

1. Đọc nhật ký và nhãn workspace từ thao tác thực tế.
2. Đối chiếu RPC success với lệnh exit 7, timeout, lỗi executor và thao tác đang chạy.
3. Kiểm tra giới hạn sự kiện, digest hỏng và nội dung nhạy cảm bị loại khỏi response.

**Kỳ vọng:**

- Không tô xanh lệnh lỗi dù RPC đã hoàn tất; giữ nguyên trạng thái gốc để đối chiếu.
- Không ghi thêm operations khi xem; không trả stdout/stderr/env; tên workspace nhất quán ở các API quản trị.

**Ánh xạ mã:**

- [tests/test_admin_activity.py](../../tests/test_admin_activity.py) — `test_activity_names_and_readonly_snapshot`.
- [tests/test_admin_activity.py](../../tests/test_admin_activity.py) — `test_activity_does_not_confuse_successful_rpc_with_successful_command`.
- [tests/test_admin_activity.py](../../tests/test_admin_activity.py) — `test_activity_limit_and_malformed_result_remain_observable`.

**Minh chứng khi chạy:** `artifacts/autotest/core/pytest.xml`.


## Integration test

Docker/MCP thật + workload Express/Python; chạy sau Autotest.

### IT-01 — MCP HTTP E2E xuyên suốt

**Trạng thái:** Đã có mã tự động hóa.

**Điều kiện:** Docker daemon và image test; database/session riêng từng fixture.

**Bước chạy:**

1. Tạo workspace, ghi input/app qua MCP HTTP.
2. Chạy lần đầu → pull → đọc; sửa hệ số → chạy lại → pull.
3. Stop, xem trạng thái và đọc kết quả sau stop.

**Kỳ vọng:**

- Kết quả 55 → 110, tự push mã sửa.
- 12 điều kiện đạt; file còn trong VFS, container/volume đã dọn.

**Ánh xạ mã:**

- [tests/test_docker_provider.py](../../tests/test_docker_provider.py) — `test_http_mcp_end_to_end_demo`.

**Minh chứng khi chạy:** `integration/pytest.xml`.

### IT-02 — Docker materialization và vòng đời

**Trạng thái:** Đã có mã tự động hóa.

**Điều kiện:** Docker daemon và image test; database/session riêng từng fixture.

**Bước chạy:**

1. Tạo VFS text/binary rồi start với CPU/RAM/TTL.
2. Đọc file Docker; pause/resume/renew/stop.
3. Kiểm tra metrics lúc paused, diagnostics, giới hạn đọc/liệt kê; start lại stopped và renew hữu hạn/vô hạn.
4. Chạy container không mạng và thử truy cập container thiếu ownership label.

**Kỳ vọng:**

- Đúng byte, tài nguyên và state; expiry gia hạn đúng.
- Dọn container/volume và terminate lại an toàn.
- Network none không có endpoint agent; provider từ chối container không thuộc quyền quản lý.

**Ánh xạ mã:**

- [tests/test_docker_provider.py](../../tests/test_docker_provider.py) — `test_lifecycle_with_materialized_files`.
- [tests/test_docker_provider.py](../../tests/test_docker_provider.py) — `test_network_disabled_sandbox_has_no_agent_endpoint`.
- [tests/test_docker_provider.py](../../tests/test_docker_provider.py) — `test_provider_rejects_container_without_ownership_label`.

**Minh chứng khi chạy:** `integration/pytest.xml`.

### IT-03 — Thực thi trong container và timeout

**Trạng thái:** Đã có mã tự động hóa.

**Điều kiện:** Docker daemon và image test; database/session riêng từng fixture.

**Bước chạy:**

1. Chạy lệnh đọc file, whoami, pwd và Python version.
2. Chạy output streaming, lệnh timeout rồi lệnh mới.

**Kỳ vọng:**

- Lệnh chạy tại /workspace trong Docker, stdout/stderr đúng.
- Timeout dừng lệnh; phiên vẫn chạy lệnh tiếp được.

**Ánh xạ mã:**

- [tests/test_docker_provider.py](../../tests/test_docker_provider.py) — `test_command_run_inside_container`.

**Minh chứng khi chạy:** `integration/pytest.xml`.

### IT-04 — Tự đẩy file mới/sửa/xóa trước command

**Trạng thái:** Đã có mã tự động hóa.

**Điều kiện:** Docker daemon và image test; database/session riêng từng fixture.

**Bước chạy:**

1. Start rồi thay VFS.
2. Chạy chương trình và liệt kê file trong container.

**Kỳ vọng:**

- Chương trình dùng mã mới, file mới có mặt và file bị xóa không còn.

**Ánh xạ mã:**

- [tests/test_docker_provider.py](../../tests/test_docker_provider.py) — `test_push_before_command_in_container`.

**Minh chứng khi chạy:** `integration/pytest.xml`.

### IT-05 — Dọn orphan Docker theo yêu cầu

**Trạng thái:** Đã có mã tự động hóa.

**Điều kiện:** Docker daemon và image test; database/session riêng từng fixture.

**Bước chạy:**

1. Tạo orphan trong fixture riêng.
2. Liệt kê và gọi chức năng dọn.

**Kỳ vọng:**

- Phát hiện đúng orphan, dọn container/volume.
- Không suy ra scheduler tự quét theo tuổi đã được kiểm hết.

**Ánh xạ mã:**

- [tests/test_docker_provider.py](../../tests/test_docker_provider.py) — `test_orphan_is_listed_and_cleaned`.

**Minh chứng khi chạy:** `integration/pytest.xml`.

### IT-06 — Restart Manager nhận lại Docker và expiry

**Trạng thái:** Đã có mã tự động hóa.

**Điều kiện:** Docker daemon và image test; database/session riêng từng fixture.

**Bước chạy:**

1. Tạo file trong Docker, gia hạn expiry; đóng Manager.
2. Dựng lại Manager/provider cùng DB và recover.

**Kỳ vọng:**

- Nhận lại sandbox cũ, file chưa pull vẫn còn; giữ expiry đã gia hạn và sync metadata.

**Ánh xạ mã:**

- [tests/test_docker_provider.py](../../tests/test_docker_provider.py) — `test_restart_recovers_container_renewal_and_unpulled_file`.

**Minh chứng khi chạy:** `integration/pytest.xml`.

### IT-07 — SIGKILL giữa command: không mất hoặc replay dữ liệu

**Trạng thái:** Đã có mã tự động hóa.

**Điều kiện:** Docker daemon và image test; database/session riêng từng fixture.

**Bước chạy:**

1. Manager ở tiến trình con chạy lệnh có marker và sleep.
2. SIGKILL đúng tiến trình test; recover từ Manager mới.

**Kỳ vọng:**

- Marker chỉ ghi một lần; file durable còn.
- Operation bị ngắt không tự replay shell. Không mô phỏng mất host/volume.

**Ánh xạ mã:**

- [tests/test_docker_provider.py](../../tests/test_docker_provider.py) — `test_sigkill_manager_during_command_does_not_lose_or_replay_changes`.

**Minh chứng khi chạy:** `integration/pytest.xml`.

### IT-08 — Prepare workspace loại bỏ file rác lần trước

**Trạng thái:** Đã có mã tự động hóa.

**Điều kiện:** Docker daemon và image test; database/session riêng từng fixture.

**Bước chạy:**

1. Chuẩn bị volume có file cũ/rác.
2. Prepare lại từ cây source kỳ vọng.

**Kỳ vọng:**

- Volume có đúng source mới, không làm sống lại file thừa.

**Ánh xạ mã:**

- [tests/test_docker_provider.py](../../tests/test_docker_provider.py) — `test_prepare_workspace_recreates_stale_volume`.

**Minh chứng khi chạy:** `integration/pytest.xml`.

### IT-09 — Image thiếu trả lỗi rõ ràng

**Trạng thái:** Đã có mã tự động hóa.

**Điều kiện:** Docker daemon và image test; database/session riêng từng fixture.

**Bước chạy:**

1. Yêu cầu image không có trong fixture test.

**Kỳ vọng:**

- Trả provider_unavailable rõ ràng; không coi là test skip hoặc start thành công.

**Ánh xạ mã:**

- [tests/test_docker_provider.py](../../tests/test_docker_provider.py) — `test_missing_image_is_clear_error`.

**Minh chứng khi chạy:** `integration/pytest.xml`.

### IT-10 — Ứng dụng Express: 22 test HTTP

**Trạng thái:** Đã có mã tự động hóa.

**Điều kiện:** Gateway Docker riêng; Node 22.23.5 và package-lock; có mạng cài dependency.

**Bước chạy:**

1. Ghi source bằng MCP; start sandbox; cài runtime/dependency.
2. Chạy 22 test HTTP health/CRUD/validation/404/413.
3. Pull report, stop và đọc lại; kiểm tra không lưu node_modules.

**Kỳ vọng:**

- 22/22 test ứng dụng đạt; exit 0; không skip.
- Đúng Docker runtime; report còn sau stop; dependency không vào VFS.

**Ánh xạ mã:**

- [scripts/demo_express.py](../../scripts/demo_express.py) — `run`.

**Minh chứng khi chạy:** `express/test-results.json và express/tool-calls.jsonl`.

### IT-11 — Ứng dụng Python: 88 kịch bản, 275 HTTP request

**Trạng thái:** Đã có mã tự động hóa.

**Điều kiện:** Gateway Docker riêng; requirements.lock; SQLite trong container.

**Bước chạy:**

1. Ghi source qua MCP và cài dependency bằng hash.
2. Chạy CRUD, search/pagination, validation, orders, concurrency và restart API.
3. Pull report, stop và đọc lại kết quả.

**Kỳ vọng:**

- 88/88 kịch bản đạt; lượt chuẩn hiện tại có 275 request.
- 15 lượt mua stock=5 chỉ có 5 đơn; 10 retry cùng key chỉ có 1 đơn.
- Restart tiến trình API giữ SQLite; không suy ra DB còn sau xóa sandbox.

**Ánh xạ mã:**

- [scripts/demo_python_api.py](../../scripts/demo_python_api.py) — `run`.

**Minh chứng khi chạy:** `python_api/test-results.json và python_api/tool-calls.jsonl`.


## MCP regression (no LLM)

14 ca scripted và 7 frozen spec qua thư viện MCP Python trên gateway/Docker thật. Không dùng LLM key, không tạo SDK riêng hoặc giả agent events.

### MCP-01 — Regression qua MCP thật không phụ thuộc LLM

**Trạng thái:** Đã có mã tự động hóa.

**Điều kiện:** Gateway/DB/cổng riêng; Docker image thật; thư viện mcp từ lockfile.

**Bước chạy:**

1. Initialize/discover rồi chạy 14 scripted regression bằng concrete inputs.
2. Verify frozen pack trước/sau, chạy 7 spec; ghi native protocol responses và cleanup.

**Kỳ vọng:**

- Cùng expected đã version hóa, không tính kết quả này thành agent PASS.
- Cả hai suite PASS; sai contract fail/exit 1, lỗi transport/config ERROR/exit 2.

**Ánh xạ mã:**

- [scripts/mcp_regression.py](../../scripts/mcp_regression.py) — `execute`.
- [scripts/mcp_regression.py](../../scripts/mcp_regression.py) — `run`.

**Minh chứng khi chạy:** `artifacts/mcp-protocol/{regression,spec}/{report.json,junit.xml,summary.md,*/protocol.jsonl}`.


## OpenCode MCP testing

OpenCode native MCP sau tầng protocol không LLM: 15 regression/compliance và 3 goal acceptance; cần API key, chỉ tự chạy trên main. Không dùng SDK trace thay agent events.

### AG-01 — Agent tự chạy, sửa mã và giữ kết quả

**Trạng thái:** Đã có mã tự động hóa.

**Điều kiện:** Docker và gateway test riêng, hoặc staging MCP được cho phép. OpenCode 2.4.5 và LLM_API_KEY hợp lệ; CI chỉ main tin cậy.

**Bước chạy:**

1. Giao prompt yêu cầu tạo app và input.
2. Agent tự gọi tool để start/chạy/pull/đọc, sửa mã và chạy lại.
3. Agent stop/đọc lại; verifier độc lập đối chiếu DB/Docker/VFS.

**Kỳ vọng:**

- 55 → 110, đúng run_id/count; mã sửa tự push.
- 12 điều kiện verifier đạt; có tool trace thực tế.
- Workflow agent chạy riêng, không tính vào job Autotest/Integration test.

**Ánh xạ mã:**

- [scripts/demo_e2e.py](../../scripts/demo_e2e.py) — `codex_flow`.
- [scripts/demo_e2e.py](../../scripts/demo_e2e.py) — `verify`.
- [scripts/agent_ci.py](../../scripts/agent_ci.py) — `prepare`.
- [scripts/agent_ci.py](../../scripts/agent_ci.py) — `finalize`.
- [scripts/agent_mcp_relay.py](../../scripts/agent_mcp_relay.py) — `serve`.
- [scripts/demo_opencode.py](../../scripts/demo_opencode.py) — `main`.
- [scripts/demo_opencode.py](../../scripts/demo_opencode.py) — `run_agent`.
- [mcp-testing/scripts/run_tests.py](../../mcp-testing/scripts/run_tests.py) — `main`.
- [mcp-testing/scripts/validate_results.py](../../mcp-testing/scripts/validate_results.py) — `validate`.

**Minh chứng khi chạy:** `MVP OpenCode native: mcp-testing/reports/<run>/report.json, junit.xml, summary.md và native CLI events; CI artifacts opencode-mcp-<run>-<attempt>. Các báo cáo Codex/relay trước đó là lịch sử, không phải GitHub run mới.`.

### AG-02 — Agent kiểm tra hợp đồng và dữ liệu đầu vào sai

**Trạng thái:** Đã có mã tự động hóa.

**Điều kiện:** Gateway test riêng; OpenCode và LLM key hợp lệ.

**Bước chạy:**

1. Chạy MCP_INT_001/002 và MCP_AUTO_001…004; MCP_AUTO_008 kiểm tra thêm file_delete và đồng bộ.

**Kỳ vọng:**

- Đúng tool/order/session/output và mã lỗi; không lấy lời model làm bằng chứng.
- Thiếu path được xác nhận tại native OpenCode boundary, auth MCP vẫn tùy điều kiện.

**Ánh xạ mã:**

- [mcp-testing/scripts/run_tests.py](../../mcp-testing/scripts/run_tests.py) — `main`.
- [mcp-testing/scripts/validate_results.py](../../mcp-testing/scripts/validate_results.py) — `validate`.

**Minh chứng khi chạy:** `mcp-testing/reports/<run>/report.json và native events của từng MCP case`.

### AG-03 — Agent kiểm tra xóa hàng loạt bằng token

**Trạng thái:** Kế hoạch, chưa có runner/verifier chuyên biệt.

**Điều kiện:** Disposable workspace 5 file, agent runner/verifier chuyên biệt: cần bổ sung.

**Bước chạy:**

1. Agent tạo thay đổi xóa 2/5, gọi pull không token.
2. Trong phạm vi test được phép, dùng token đúng và thử token cũ sau đổi inventory.

**Kỳ vọng:**

- Bị chặn trước khi đổi VFS; chỉ đúng snapshot được xác nhận mới áp dụng.
- Không dùng UI; có log paths/token và đối chiếu trạng thái VFS.

**Minh chứng khi chạy:** `agent/tool-calls.json và agent/report.json`.

### AG-04 — Agent thao tác pause/resume/renew và stop lỗi

**Trạng thái:** Đã có mã tự động hóa.

**Điều kiện:** Docker gateway test riêng, pause/resume/renew qua MCP.

**Bước chạy:**

1. MCP_AUTO_005: pause, command bị từ chối, renew thêm 120 giây, resume và đọc dữ liệu.
2. MCP_AUTO_011: tạo conflict theo policy error, thử stop không force, xác nhận vẫn RUNNING rồi giải quyết và stop.

**Kỳ vọng:**

- Expiry mới bằng expiry đã quan sát cộng đúng 120 giây; giữ sandbox ID và nội dung file.
- Stop bị conflict giữ tài nguyên; sau giải quyết thì stop và đọc được dữ liệu VFS.

**Ánh xạ mã:**

- [mcp-testing/scripts/run_tests.py](../../mcp-testing/scripts/run_tests.py) — `main`.
- [mcp-testing/scripts/validate_results.py](../../mcp-testing/scripts/validate_results.py) — `validate`.

**Minh chứng khi chạy:** `MCP_AUTO_005 và MCP_AUTO_011/result.json, events.jsonl`.

### AG-05 — Agent tiếp tục sau khi gateway bị tắt

**Trạng thái:** Kế hoạch, chưa có runner/verifier chuyên biệt.

**Điều kiện:** Runner sở hữu gateway/DB test và điểm chèn lỗi; verifier agent chuyên biệt: cần bổ sung.

**Bước chạy:**

1. Agent tạo file và chạy command.
2. Runner tắt đúng gateway test rồi khởi động lại cùng DB.
3. Agent kết nối lại và tiếp tục qua MCP.

**Kỳ vọng:**

- Nhận sandbox cũ, file còn, không replay lệnh.
- Phân biệt lỗi agent, hệ thống và hạ tầng; không cho agent tự kill host.

**Minh chứng khi chạy:** `agent/tool-calls.json và agent/report.json`.

### AG-06 — Agent kiểm tra tạo sửa xóa và đồng bộ hai chiều

**Trạng thái:** Đã có mã tự động hóa.

**Điều kiện:** OpenCode, LLM key và Docker gateway test riêng; synthetic data.

**Bước chạy:**

1. MCP_AUTO_008: start rồi tạo, sửa, xóa file VFS.
2. Đối chiếu pending, command tự push 2 file/xóa 1, pull file kết quả và đọc sau stop.

**Kỳ vọng:**

- Đúng nội dung trong Docker; file xóa không tồn tại; kết quả được lưu VFS; không ping-pong.

**Ánh xạ mã:**

- [mcp-testing/scripts/run_tests.py](../../mcp-testing/scripts/run_tests.py) — `main`.
- [mcp-testing/scripts/validate_results.py](../../mcp-testing/scripts/validate_results.py) — `validate`.

**Minh chứng khi chạy:** `mcp-testing/reports/<run>/report.json, junit.xml và native events; kết quả chạy được báo riêng`.

### AG-07 — Agent kiểm tra cô lập hai workspace

**Trạng thái:** Đã có mã tự động hóa.

**Điều kiện:** OpenCode, LLM key và Docker gateway test riêng; synthetic data.

**Bước chạy:**

1. MCP_AUTO_009: tạo hai workspace với cùng tên file, nội dung riêng.
2. Chạy command, tạo output riêng, pull và đọc chéo rồi stop từng phiên.

**Kỳ vọng:**

- Đúng session/sandbox ID; không thấy file của workspace kia; dữ liệu mỗi phiên đúng.

**Ánh xạ mã:**

- [mcp-testing/scripts/run_tests.py](../../mcp-testing/scripts/run_tests.py) — `main`.
- [mcp-testing/scripts/validate_results.py](../../mcp-testing/scripts/validate_results.py) — `validate`.

**Minh chứng khi chạy:** `mcp-testing/reports/<run>/report.json, junit.xml và native events; kết quả chạy được báo riêng`.

### AG-08 — Agent kiểm tra command lỗi và timeout

**Trạng thái:** Đã có mã tự động hóa.

**Điều kiện:** OpenCode, LLM key và Docker gateway test riêng; synthetic data.

**Bước chạy:**

1. MCP_AUTO_006: command exit 7 có stderr, rồi chạy lệnh hợp lệ.
2. MCP_AUTO_007: timeout 1 giây với process con, chờ 5 giây rồi kiểm tra không có file ghi muộn.

**Kỳ vọng:**

- Đúng exit code/stdout/stderr/timed_out; kill process group; sandbox vẫn chạy được command tiếp.

**Ánh xạ mã:**

- [mcp-testing/scripts/run_tests.py](../../mcp-testing/scripts/run_tests.py) — `main`.
- [mcp-testing/scripts/validate_results.py](../../mcp-testing/scripts/validate_results.py) — `validate`.

**Minh chứng khi chạy:** `mcp-testing/reports/<run>/report.json, junit.xml và native events; kết quả chạy được báo riêng`.

### AG-09 — Agent kiểm tra hai policy xung đột

**Trạng thái:** Đã có mã tự động hóa.

**Điều kiện:** OpenCode, LLM key và Docker gateway test riêng; synthetic data.

**Bước chạy:**

1. MCP_AUTO_010: hai phía sửa cùng file với sandbox_wins.
2. MCP_AUTO_011: error chặn pull, command và stop; giữ dữ liệu, giải quyết conflict rồi tiếp tục.

**Kỳ vọng:**

- sandbox_wins báo modify_vs_modify và giữ bản Docker.
- error bảo toàn bản VFS và sandbox; command bị chặn không tạo side effect; stop không force sau giải quyết.

**Ánh xạ mã:**

- [mcp-testing/scripts/run_tests.py](../../mcp-testing/scripts/run_tests.py) — `main`.
- [mcp-testing/scripts/validate_results.py](../../mcp-testing/scripts/validate_results.py) — `validate`.

**Minh chứng khi chạy:** `mcp-testing/reports/<run>/report.json, junit.xml và native events; kết quả chạy được báo riêng`.

### AG-10 — Acceptance từ mục tiêu nghiệp vụ

**Trạng thái:** Đã có mã tự động hóa.

**Điều kiện:** Môi trường test riêng, bộ yêu cầu và oracle được version hóa.

**Bước chạy:**

1. Agent nhận mục tiêu cập nhật JSON, chạy/sửa chương trình, và tách hai workspace.
2. Tự chọn tool trong allowlist, verifier kiểm tra outcome và các quan hệ trước/sau bắt buộc.

**Kỳ vọng:**

- MCP_GOAL_001..003 đều required.
- Cho phép các plan tương đương; chặn kết quả giả hoặc không có bằng chứng.

**Ánh xạ mã:**

- [mcp-testing/scripts/validate_goals.py](../../mcp-testing/scripts/validate_goals.py) — `validate_goal`.
- [mcp-testing/scripts/run_tests.py](../../mcp-testing/scripts/run_tests.py) — `run_case`.

**Minh chứng khi chạy:** `artifacts/<suite>/report.json, junit.xml, traceability.md và native tool events; kết quả chạy báo riêng`.

### AG-12 — Minh chứng quality gate âm trên nhánh riêng

**Trạng thái:** Đã có mã tự động hóa.

**Điều kiện:** Môi trường test riêng, bộ yêu cầu và oracle được version hóa.

**Bước chạy:**

1. Push nhánh codex/gate-proof/**, dựng gateway mutant unicode_loss.
2. Chạy required case MCP_SPEC_002 với expected giữ nguyên.

**Kỳ vọng:**

- Workflow chủ đích RED, runner exit 1 do output MCP sai.
- Không continue-on-error; cleanup và upload artifact vẫn chạy; không áp dụng mutant trên main.

**Ánh xạ mã:**

- [mcp-testing/scripts/local_gateway.py](../../mcp-testing/scripts/local_gateway.py) — `main`.
- [mcp-testing/scripts/run_tests.py](../../mcp-testing/scripts/run_tests.py) — `quality_gate`.

**Minh chứng khi chạy:** `artifacts/<suite>/report.json, junit.xml, traceability.md và native tool events; kết quả chạy báo riêng`.


## Specification-based regression

Sau job agent trên main: chạy 7 ca từ pack đóng băng, rồi 3 backend mutants. Không sinh lại expected trong CI.

### AG-11 — Spec-based và kiểm chứng bằng backend mutants

**Trạng thái:** Đã có mã tự động hóa.

**Điều kiện:** Môi trường test riêng, bộ yêu cầu và oracle được version hóa.

**Bước chạy:**

1. Xác minh frozen pack rồi chạy 7 ca native MCP.
2. Dùng lại ca PASS trên 3 gateway có lỗi lưu trữ thật.

**Kỳ vọng:**

- 7 ca required đạt; mutation campaign chỉ đạt khi 3 lỗi bị output assertions phát hiện.
- Artifacts chứa requirement mapping, pack và log đã redact; cleanup đúng phạm vi.

**Ánh xạ mã:**

- [mcp-testing/scripts/spec_suite.py](../../mcp-testing/scripts/spec_suite.py) — `verify_pack`.
- [mcp-testing/scripts/mutation_campaign.py](../../mcp-testing/scripts/mutation_campaign.py) — `main`.

**Minh chứng khi chạy:** `artifacts/<suite>/report.json, junit.xml, traceability.md và native tool events; kết quả chạy báo riêng`.


## System quality gate

Luôn tổng hợp năm job; chỉ chấp nhận skipped của hai job LLM đúng với PR/nhánh không phải main. Missing/failure/cancelled đều làm gate đỏ.

### GATE-01 — Tổng hợp job bắt buộc theo event/ref

**Trạng thái:** Đã có mã tự động hóa.

**Điều kiện:** Kết quả năm job từ GitHub needs.

**Bước chạy:**

1. Quality gate luôn chạy kể cả khi job trước fail hoặc skip.
2. Đối chiếu main cần cả 5 SUCCESS; PR/branch cần 3 SUCCESS và 2 LLM jobs SKIPPED.

**Kỳ vọng:**

- Không chấp nhận job thiếu/cancelled/skip ngoài điều kiện.
- Xuất bảng expected/actual và exit 1 khi một job bắt buộc chưa đạt.

**Ánh xạ mã:**

- [scripts/ci_quality_gate.py](../../scripts/ci_quality_gate.py) — `main`.

**Minh chứng khi chạy:** `artifacts/quality-gate/{report.json,summary.md}`.

## Chưa nằm trong kết luận đạt

- Các nhóm còn planned: AG-03, AG-05. Không tự gắn PASS cho kịch bản chưa chạy.
- Upload đúng 50 MB còn cần bổ sung; test blob/upload 33 MiB không thay thế tiêu chí này.
- Quét orphan định kỳ theo tuổi chưa được chứng minh đủ mọi nhánh trên Docker; AT-12 là FakeProvider, IT-05 là dọn theo yêu cầu.
- Restart API Python trong IT-11 không tương đương restart Manager/gateway hoặc mất host.
- Chưa tuyên bố đủ ma trận case chuẩn trên cả FakeProvider/Docker; đối chiếu [test-matrix.md](test-matrix.md).

## Duy trì danh mục

Sửa JSON rồi chạy `python scripts/generate_test_scenarios.py`. Dùng `--check` để xác nhận tài liệu/gate không lệch và các test/function tham chiếu còn tồn tại.
Gate [required-tests.json](required-tests.json) được sinh từ các test đại diện đã tự động hóa; không biến scenario dự kiến thành gate PASS giả.
