# Báo cáo kết quả kiểm thử tuần 4 theo kịch bản

**Dự án:** Sandbox Kit Clone.  
**Ngày thực hiện kiểm chứng:** 03/12/2026, múi giờ Việt Nam (UTC+7).  
**Phạm vi:** phục hồi sau sự cố, vòng đời sandbox, bảo vệ dữ liệu và ghi vết thao tác.  
**Cách trình bày:** 8 kịch bản nghiệp vụ chính, mỗi kịch bản có mục tiêu, cách thực hiện, kết quả mong đợi, kết quả thực tế và minh chứng.

## 1. Tổng quan kết quả

| Nội dung | Kết quả lần chạy mới nhất |
| :--- | :--- |
| Toàn bộ kiểm thử tự động của dự án | **220/220 passed** |
| Failed / errors / skipped | **0 / 0 / 0** |
| Thời gian pytest | **42,78 giây** |
| Nhóm test liên quan phục hồi, vòng đời và đồng bộ W4 | **62/62 passed**, là tập con của 220 |
| Test Docker thật | **8/8 passed**, nằm trong tổng 220 |
| Kiểm chứng qua server HTTP/MCP và Docker thật | **11/11 kịch bản đạt**, được ghi nhận riêng với pytest |
| Bộ ảnh minh chứng | **11 ảnh**, kèm log và dữ liệu kiểm chứng |
| Cảnh báo của pytest | **3 cảnh báo deprecation**, không phải lỗi kiểm thử |
| Ruff / kiểm tra TypeScript và build giao diện | **Đạt** ở đợt kiểm chứng trước khi chụp ảnh |

**Quy tắc đọc số liệu:** 8 kịch bản dưới đây là cách nhóm tình huống để báo cáo, không phải chỉ có 8 test. Một kịch bản có nhiều biến thể kiểm thử và có thể dùng chung test với kịch bản khác. Không cộng 220 + 62 + 8 để tính tổng. Nhóm 62 test cũng bao gồm hồi quy từ các tuần trước.

| Mã | Kịch bản chính | Kết quả trong phạm vi đã kiểm chứng |
| :--- | :--- | :--- |
| KB-01 | Phục hồi sau khi server bị tắt đột ngột | Đạt — có Docker thật, HTTP và ảnh |
| KB-02 | Bị ngắt giữa lúc tạo sandbox hoặc đồng bộ | Đạt — chèn lỗi có chủ đích bằng test tự động |
| KB-03 | Dọn sandbox hết hạn nhưng giữ file | Đạt — có Docker thật, HTTP và ảnh |
| KB-04 | Bảo vệ phiên PAUSED, phiên bận và thời hạn không hợp lệ | Đạt — PAUSED có ảnh Docker; các nhánh còn lại có test tự động |
| KB-05 | Phát hiện và dọn sandbox/volume mồ côi | Đạt — chính sách quét bằng FakeProvider; dọn tài nguyên Docker qua REST |
| KB-06 | Dừng sandbox đang PAUSED | Đạt — Docker qua HTTP và test nhánh lỗi bằng FakeProvider |
| KB-07 | Chặn xóa hàng loạt và kiểm tra xác nhận | Đạt — test tự động, HTTP/MCP và ảnh UI |
| KB-08 | An toàn lệnh, quota và sổ thao tác | Đạt — test tự động, HTTP và ảnh kiểm tra chính sách |

## 2. Kết quả theo từng kịch bản

### KB-01 — Phục hồi sau khi server bị tắt đột ngột

**Mục tiêu:** tiếp tục được phiên làm việc và giữ file chưa nhận về VFS khi tiến trình điều phối gặp sự cố.

**Điều kiện:** Docker container và volume còn tồn tại; server có dữ liệu phiên và mốc thời hạn trong database.

**Cách thực hiện:**

1. Tạo sandbox, gia hạn thời gian sống và chạy lệnh tạo file trong sandbox.
2. Chưa nhận file về VFS, dùng `kill -9` tắt đúng tiến trình server demo.
3. Khởi động server mới với cùng thư mục dữ liệu.
4. Kiểm tra sandbox ID, thời hạn gia hạn và nội dung file; gọi pull để nhận file về kho.
5. Ở biến thể ngắt khi lệnh còn chạy, dùng file đếm thực thi để phát hiện lệnh bị chạy lại.

**Kết quả mong đợi:** server nhận lại đúng sandbox cũ; thời hạn và nội dung file còn nguyên; lệnh cũ không tự chạy lại.

**Kết quả thực tế:**

- Đợt chụp ảnh: PID server `19365` bị kill và được thay bằng `31967`; sandbox vẫn là `skc-9e917f2085`.
- `recovery-evidence.txt` chưa có trong VFS trước sự cố, nhưng vẫn đọc được nội dung `MINH CHUNG PHUC HOI W4` sau boot và được nhận về thành công.
- API xác nhận thời hạn gia hạn giữ nguyên.
- Đợt HTTP ngắt giữa lệnh: file `executions.txt` chỉ ghi `once` đúng một lần; file `recovered.txt` còn nội dung `durable`.

**Kết luận:** **Đạt** với sự cố tiến trình server khi Docker/container/volume vẫn còn. Chưa thử mất cả máy chủ Docker hoặc ổ đĩa.

**Minh chứng:** ảnh 02–04; dữ liệu `recovery` trong [screenshot-scenarios.json](w4-evidence-2026-12-03/screenshot-scenarios.json); kịch bản kill server trong [kết quả HTTP/MCP](w4-evidence-2026-12-03/http-mcp-live-results.json). Test tiêu biểu: `test_restart_recovers_container_renewal_and_unpulled_file`, `test_sigkill_manager_during_command_does_not_lose_or_replay_changes`.

![KB-01: cùng sandbox và file còn nguyên sau phục hồi](w4-evidence-2026-12-03/03-sau-phuc-hoi-cung-sandbox-file-con-nguyen.jpg)

### KB-02 — Bị ngắt giữa lúc tạo sandbox hoặc đồng bộ

**Mục tiêu:** phục hồi được trạng thái khi một thao tác mới hoàn thành một phần; chạy lại không làm sai dữ liệu hoặc tăng revision vô ích.

**Cách thực hiện:** dùng test chèn lỗi có chủ đích tại các điểm sau:

1. Container đã tạo nhưng chưa ghi sandbox ID vào database.
2. Đã ghi ID nhưng chưa hoàn tất xác nhận file seed.
3. Trước khi ghi mốc đồng bộ vào database hệ thống.
4. Giữa Tx-A — đã lưu xác nhận file trong DB dự án — và Tx-B — chưa cập nhật watermark hệ thống.
5. Pull đã ghi nội dung file nhưng chưa cập nhật baseline `synced_sha256`.

Sau mỗi điểm gây lỗi, dựng lại Manager, chạy phục hồi rồi gọi lại thao tác đồng bộ phù hợp.

**Kết quả mong đợi:** tìm lại container theo nhãn session; giữ baseline đã bền vững; hoàn tất phần trạng thái còn thiếu mà không seed đè volume, gửi lại file đã được xác nhận hoặc tạo thêm revision khi nội dung không đổi.

**Kết quả thực tế:** ba biến thể ngắt khi start đều nhận lại được container và đóng thao tác cũ ở trạng thái bị ngắt. Ca ngắt giữa Tx-A và Tx-B giữ watermark cũ, push lại gửi **0 file** và sửa mốc đồng bộ. Ca pull ghi xong nội dung nhưng chưa cập nhật baseline chỉ đánh dấu lại `synced`, revision không tăng thêm.

**Kết luận:** **Đạt** ở các điểm lỗi được mô phỏng. Đây là kiểm thử có chủ đích bằng FakeProvider và gRPC thật trên host ở bài push; không gọi đây là thử mất điện vật lý ngẫu nhiên trên Docker host.

**Minh chứng:** [JUnit](w4-evidence-2026-12-03/pytest.xml), nhóm `test_crash_during_start_recovers_container_by_session_label` với 3 tham số, `test_restart_between_project_ack_and_system_watermark_is_idempotent`, `test_restart_after_pull_write_before_baseline_does_not_duplicate_revision`. Không có ảnh UI riêng cho các điểm ngắt nội bộ này.

### KB-03 — Dọn sandbox hết hạn nhưng giữ file

**Mục tiêu:** giải phóng container và volume sau khi hết hạn, đồng thời lưu lại file do lệnh tạo ra.

**Cách thực hiện:**

1. Tạo sandbox TTL ngắn và chạy lệnh ghi `ttl-evidence.txt`; chưa pull file về kho.
2. Sau khi TTL đã qua, cho phiên RUNNING để runner xử lý.
3. Kiểm tra trạng thái phiên, sự tồn tại của container/volume và nội dung VFS.
4. Ở test biến thể, gây lỗi pull rồi kiểm tra hệ thống có giữ tài nguyên; gọi lại chu kỳ bảo trì để kiểm tra chạy lặp an toàn.

**Kết quả mong đợi:** nhận file về VFS trước khi xóa container/volume; phiên về STANDBY. Pull lỗi thì không xóa tài nguyên.

**Kết quả thực tế:** workspace `cefe01306b14` về **Chờ bật (STANDBY)**; container `skc-0b984db1e3` và volume tương ứng không còn. File `ttl-evidence.txt` vẫn có trong VFS với nội dung `DU LIEU DUOC GIU TRUOC KHI DON TTL`. Nhánh pull lỗi giữ container/volume; chu kỳ dọn lặp không tạo tác động thêm.

**Kết luận:** **Đạt**. Runner demo dùng chu kỳ 1 giây để giảm thời gian chờ, mặc định hệ thống là 30 giây.

**Minh chứng:** ảnh 09–10; dữ liệu `ttl` trong [screenshot-scenarios.json](w4-evidence-2026-12-03/screenshot-scenarios.json); các test `test_ttl_pulls_before_cleanup_and_repeated_cycle_is_safe`, `test_ttl_with_pull_failure_keeps_sandbox_and_volume`.

![KB-03: file được giữ trong VFS sau khi sandbox và volume đã bị dọn](w4-evidence-2026-12-03/10-file-ttl-duoc-giu-trong-vfs.jpg)

### KB-04 — Bảo vệ phiên PAUSED, phiên đang bận và thời hạn không hợp lệ

**Mục tiêu:** tránh dọn nhầm sandbox đang được dùng hoặc không có đủ thông tin thời hạn.

**Cách thực hiện:**

1. Tạo sandbox TTL 10 giây, tạm dừng rồi chờ hơn 11 giây.
2. Kiểm tra sandbox vẫn PAUSED dù TTL đã qua; sau resume mới chuyển sang xử lý của KB-03.
3. Trong test tự động, giữ khóa phiên mô phỏng lệnh đang chạy rồi kích hoạt bảo trì.
4. Thử thời hạn `NULL`, rỗng, sai định dạng và ngày giờ thiếu múi giờ.
5. Thử DB ghi RUNNING nhưng provider thực tế báo PAUSED.

**Kết quả mong đợi:** PAUSED và phiên có khóa bận không bị dọn; thời hạn không hợp lệ không gây xóa nhầm; trạng thái thực tế PAUSED được bảo vệ dù DB lệch.

**Kết quả thực tế:** UI đồng thời hiển thị **Tạm dừng**, **thực tế: paused**, **đã quá hạn**, và sandbox vẫn tồn tại. Các biến thể khóa bận, thời hạn không hợp lệ và DB/provider lệch đều giữ nguyên tài nguyên trong test tự động.

**Kết luận:** **Đạt**. Hệ thống bảo vệ sandbox trong lúc PAUSED; sau resume, TTL đã qua có thể được xử lý ngay. Kết quả này không có nghĩa đồng hồ TTL được đóng băng.

**Minh chứng:** ảnh 08; `test_command_lock_defers_ttl_cleanup`, `test_invalid_or_missing_expiry_never_triggers_cleanup` (4 biến thể), `test_paused_provider_with_running_db_is_protected_from_ttl` và test PAUSED sau phục hồi.

![KB-04: sandbox vẫn PAUSED dù đã quá hạn](w4-evidence-2026-12-03/08-paused-van-ton-tai-du-da-qua-ttl.jpg)

### KB-05 — Phát hiện và dọn sandbox/volume mồ côi

**Mục tiêu:** giải phóng tài nguyên không còn phiên quản lý, đồng thời tránh xóa sandbox đang tạo hoặc đang được dùng.

**Cách thực hiện:**

1. Với FakeProvider, tạo tài nguyên trẻ/chưa đủ tuổi, tài nguyên đã đủ tuổi, PAUSED và STARTING chưa ghi ID.
2. Chạy bảo trì với công tắc orphan bật và tắt; kiểm tra tài nguyên được giữ hoặc dọn đúng chính sách.
3. Tạo volume rời và kiểm tra không dọn volume thuộc phiên còn hoạt động.
4. Với Docker thật, tạo container và volume riêng cho bài kiểm tra, quan sát danh sách orphan rồi gọi REST dọn đúng tài nguyên đó.

**Kết quả mong đợi:** chỉ dọn tài nguyên đủ điều kiện; giữ tài nguyên trẻ/PAUSED/STARTING/đang dùng. Khi dọn Docker phải xóa cả container lẫn volume.

**Kết quả thực tế:** test chính sách tuổi, công tắc tắt, STARTING chưa ghi ID và volume rời đều đạt. Kiểm chứng HTTP trên Docker phát hiện orphan đã tạo và dọn được cả container lẫn volume.

**Kết luận:** **Đạt trong phạm vi đã kiểm chứng**. Quét tự động theo tuổi được kiểm tra bằng FakeProvider; Docker thật đã kiểm tra dọn qua REST. Chưa kiểm chứng trực tiếp mọi nhánh của scheduler orphan định kỳ trên Docker.

**Minh chứng:** `test_orphan_age_starting_paused_and_switches`, `test_orphan_volume_cleanup_is_separate_from_active_volume`, `test_cleanup_during_container_creation_protects_unrecorded_id`, `test_orphan_is_listed_and_cleaned`; kịch bản orphan trong [kết quả HTTP/MCP](w4-evidence-2026-12-03/http-mcp-live-results.json). Không có ảnh riêng cho scheduler orphan.

### KB-06 — Dừng sandbox đang PAUSED

**Mục tiêu:** giữ thay đổi chưa pull khi người dùng dừng một sandbox đang tạm dừng.

**Cách thực hiện:**

1. Tạo file trong sandbox rồi chuyển phiên sang PAUSED.
2. Gọi stop với chế độ bình thường.
3. Kiểm tra hệ thống resume tạm, pull file, sau đó mới xóa container.
4. Ở biến thể gây lỗi pull, kiểm tra phiên có được pause lại và giữ volume.

**Kết quả mong đợi:** stop thành công phải giữ được file trong VFS; stop thất bại phải giữ sandbox/volume và đưa container trở lại PAUSED.

**Kết quả thực tế:** qua HTTP trên Docker thật, `paused-result.txt` được nhận về VFS trước khi container bị xóa; phiên về STANDBY. Test nhánh lỗi xác nhận container trở lại PAUSED và volume còn nguyên.

**Kết luận:** **Đạt**. Đây là kịch bản người dùng chủ động stop, khác với quá trình tự dọn sau TTL ở KB-03.

**Minh chứng:** `test_paused_stop_resumes_pulls_and_stops`, `test_paused_stop_failure_repauses_and_preserves_volume`, kịch bản “Stop PAUSED nhận file về trước khi xóa container” trong [kết quả HTTP/MCP](w4-evidence-2026-12-03/http-mcp-live-results.json). Không dùng ảnh TTL để coi như ảnh của thao tác stop PAUSED.

### KB-07 — Chặn xóa hàng loạt và kiểm tra xác nhận

**Mục tiêu:** tránh việc xóa nhiều file trong sandbox bị áp dụng ngay vào kho VFS mà người dùng chưa xem xét.

**Cách thực hiện:**

1. Chuẩn bị 5 file trong VFS và sandbox; xóa `demo-0.txt`, `demo-1.txt` ở sandbox.
2. Bấm **Nhận về kho** và kiểm tra hộp thoại xác nhận.
3. Bấm **Hủy**, kiểm tra hai file và tổng số file VFS.
4. Ở đợt HTTP riêng, xóa 4/11 file, lấy token; thay đổi inventory và gọi lại bằng token cũ; sau đó xác nhận token mới.
5. Chạy test các biên: 3/10, 4/10, 20/100 và 21/100 file bị xóa.

**Kết quả mong đợi:** vượt một trong hai ngưỡng **20 file** hoặc **30%** thì phải xác nhận trước mọi ghi nhận; Hủy giữ nguyên VFS; token cũ không hợp lệ khi inventory đổi; token mới áp dụng đúng kế hoạch.

**Kết quả thực tế:**

- Bộ ảnh: 2/5 = **40%**, UI liệt kê đúng hai file và yêu cầu xác nhận; sau Hủy, VFS vẫn đủ **5 file**.
- Đợt HTTP: 4/11 file trả **HTTP 409**, mã `mass_delete_blocked`; token cũ bị từ chối sau thay đổi inventory; token mới áp dụng đúng 4 thao tác xóa.
- 3/10 file = 30% và 20/100 file không vượt ngưỡng nào nên được phép; 4/10 file bị chặn vì vượt 30%, còn 21/100 bị chặn vì vượt 20 file.

**Kết luận:** **Đạt**. Hai bộ dữ liệu 2/5 và 4/11 thuộc hai lần kiểm chứng khác nhau. `sync_pull failed` trong sổ thao tác ở nhánh bị chặn là kết quả mong đợi, không phải test thất bại.

**Minh chứng:** ảnh 05–06; dữ liệu `mass_delete` trong [screenshot-scenarios.json](w4-evidence-2026-12-03/screenshot-scenarios.json); `test_mass_delete_strict_thresholds` (4 biến thể), `test_mass_delete_blocks_all_changes_confirmation_is_snapshot_bound`, `test_mass_delete_rest_and_mcp_confirmation_share_snapshot`.

![KB-07: hộp thoại xác nhận xóa 2/5 file](w4-evidence-2026-12-03/05-chan-xoa-hang-loat-2-tren-5-file.jpg)

![KB-07: sau khi Hủy, VFS vẫn có 5 file](w4-evidence-2026-12-03/06-huy-xoa-vfs-van-du-5-file.jpg)

### KB-08 — An toàn lệnh, quota và sổ thao tác

**Mục tiêu:** từ chối thao tác nguy hiểm hoặc vượt hạn mức một cách rõ ràng, giữ dữ liệu cũ và có bằng chứng truy vết.

**Cách thực hiện:**

1. Bật bộ chặn lớp 1 ở chế độ enforce, kiểm tra lệnh nguy hiểm trên UI và gửi qua đường thực thi HTTP.
2. Đối chiếu phản hồi policy, log BLOCK và bản ghi operation.
3. Ghi blob 33 MiB, sau đó thử ghi thêm 4 MiB với quota 36 MiB; so sánh revision và nội dung file cũ.
4. Chạy migration trên DB sổ thao tác cũ và kiểm tra phục hồi thao tác bị ngắt.

**Kết quả mong đợi:** thao tác bị từ chối trước khi gây thay đổi không được phép; có lỗi chuẩn hóa và dấu vết đủ đối chiếu; dữ liệu đã lưu không bị hỏng.

**Kết quả thực tế:**

| Biến thể | Thao tác kiểm tra | Kết quả thực tế |
| :--- | :--- | :--- |
| Chặn lệnh nguy hiểm | Bật lớp 1 `enforce`, kiểm tra và thử gửi `rm -rf /` qua đường thực thi | UI kiểm tra báo **BỊ CHẶN**, quy tắc `rm-root`; HTTP thực thi trả `command_blocked` |
| Ghi vết ba lớp | Kiểm tra phản hồi lỗi, log chính sách và bản ghi operation sau khi bị chặn | Có policy/warnings trong phản hồi, log BLOCK và operation failed chứa thông tin chính sách |
| Quota với file lớn | Lưu blob **33 MiB**, sau đó ghi thêm **4 MiB** với quota **36 MiB** | Trả `quota_exceeded`; revision không tăng vì lần ghi bị từ chối; file blob cũ còn nguyên |
| Migration sổ thao tác | Mở DB cũ chưa có cột `operations.session_id`, chạy khởi tạo/migration lặp lại | Dữ liệu operation cũ được giữ, migration chạy lại an toàn |
| Đánh dấu thao tác bị ngắt | Gây lỗi/kill tiến trình giữa thao tác rồi boot phục hồi | Operation bị ngắt được đánh dấu failed; lệnh shell không tự replay |


**Kết luận:** **Đạt ở các trường hợp đã kiểm tra**. Bộ chặn lệnh và quota đã có trước W4; tuần 4 hoàn thiện/bổ sung kiểm chứng ghi vết và an toàn dữ liệu. Bộ chặn theo mẫu không bảo đảm chặn mọi cách né shell.

**Minh chứng:** ảnh 07; `test_enforce_policy_records_error_response_journal_and_log`, `test_large_blob_quota_failure_keeps_existing_content_and_revision`, `test_schema_migrates_existing_operation_rows_without_loss`; dữ liệu HTTP trả `command_blocked`. Ảnh 07 là tab kiểm tra không thực thi lệnh; nhánh từ chối thực thi được chứng minh bằng log/test và HTTP.

![KB-08: kiểm tra lệnh nguy hiểm ở chế độ enforce](w4-evidence-2026-12-03/07-bo-chan-lenh-enforce.jpg)

## 3. Điều kiện kiểm chứng và giới hạn

- Provider chính: Docker thật; image `sandbox-kit/sandbox:w2`. Server/giao diện ở `http://127.0.0.1:8000/admin/` tại thời điểm chụp.
- Các test nội bộ cần tạo nhiều điểm lỗi dùng FakeProvider; test gRPC có thể chạy agent thật trên host để kiểm tra giao thức, không đồng nghĩa với cô lập Docker.
- Database demo nằm riêng tại `.run/w4-20261203/data`; dữ liệu hiện có của dự án không bị reset.
- Cấu hình demo: lớp 1 enforce, lớp 2 audit; chu kỳ bảo trì 1 giây; auto-orphan tắt để giữ tài nguyên thuộc database khác trên cùng Docker daemon.
- PoC dùng một tiến trình điều phối cho cùng vùng dữ liệu. Pull file vẫn buffer RAM; cache npm/pip dùng chung chưa triển khai.
- Các ảnh là trạng thái tại thời điểm chụp. Nhánh lỗi nội bộ không có ảnh riêng được ghi rõ và đối chiếu bằng JUnit/test, không thay bằng ảnh từ tình huống khác.
- Kết quả trên phục vụ đánh giá W4. Demo tích hợp nghiệm thu toàn bộ A1–A7 vẫn thuộc công việc tuần 5.

## 4. Kiểm thử tích hợp và hồi quy đi kèm

Ngoài tám kịch bản chính, bộ test còn kiểm tra phục hồi trước khi server phục vụ request, runner xử lý ngoại lệ và shutdown hợp tác, MCP streamable HTTP có 15 tool, API quản trị, VFS, upload/download và chạy lệnh gRPC.

| Nhóm liên quan W4 | Test case đạt |
| :--- | ---: |
| `test_lifecycle_recovery.py` | 31 |
| `test_maintenance_gateway.py` | 3 |
| `test_docker_provider.py` | 8 |
| `test_sync_push.py` | 20 |
| **Tổng nhóm liên quan W4** | **62** |

Đây là tập con của **220 test** toàn dự án. Lần chạy mới mất **42,78 giây**, không failed/error/skipped. Ba cảnh báo là cảnh báo deprecation của pytest/AnyIO và tên API MCP client cũ trong test.

![Kết quả pytest nguyên bản: 220 passed](w4-evidence-2026-12-03/11-ket-qua-220-test-pass.jpg)

## 5. Tài liệu và bằng chứng đi kèm

- [Bộ ảnh có chú thích](w4-evidence-2026-12-03/README.md), [gallery](w4-evidence-2026-12-03/index.html), [toàn bộ ảnh và log dạng ZIP](w4-evidence-2026-12-03.zip).
- [Log pytest nguyên bản](w4-evidence-2026-12-03/pytest-output.txt), [JUnit từng test case](w4-evidence-2026-12-03/pytest.xml), [số liệu tổng](w4-evidence-2026-12-03/pytest-summary.json).
- [Dữ liệu kiểm chứng đợt chụp ảnh](w4-evidence-2026-12-03/screenshot-scenarios.json), [kết quả 11 kịch bản HTTP/MCP](w4-evidence-2026-12-03/http-mcp-live-results.json), [manifest/hash ảnh](w4-evidence-2026-12-03/image-manifest.json).

## 6. Đoạn trình bày ngắn với giảng viên

> Em chia công việc tuần 4 thành tám nhóm kịch bản: phục hồi sau sự cố; phục hồi thao tác bị ngắt giữa chừng; dọn sandbox hết hạn; bảo vệ phiên đang dùng; xử lý tài nguyên mồ côi; dừng phiên PAUSED an toàn; chặn xóa hàng loạt; và kiểm tra an toàn, quota, sổ thao tác. Mỗi nhóm có điều kiện, cách kiểm tra, kết quả mong đợi và bằng chứng thực tế. Toàn dự án đạt 220/220 test, không test bỏ qua, gồm 8 test Docker thật. Các nhánh chỉ kiểm tra bằng bộ giả lập được ghi rõ, đặc biệt là quét orphan định kỳ theo tuổi; kết quả này chưa được diễn giải thành kiểm chứng mọi nhánh trên Docker hoặc nghiệm thu toàn bộ PoC.
