# Giao diện demo và giám sát — 15/12/2026

Mở [Tổng quan](http://127.0.0.1:8000/admin/) và
[Giám sát](http://127.0.0.1:8000/admin/#monitoring). Nhánh làm việc:
`codex/demo-monitoring-ui`, phát triển tiếp từ nhánh pipeline đã kiểm chứng.

## Cách trình bày trong 3–5 phút

1. Ở Tổng quan, bật **Chế độ trình bày** để tăng cỡ chữ. Bấm **Chuẩn bị demo Python**
   và xác nhận chuẩn bị workspace. Hệ thống tạo workspace mới với `app.py` và
   `input.json`; chưa tự khởi chạy chương trình.
2. Chọn **Mở kho file**: giới thiệu input là dãy số 1–10 và `MULTIPLIER = 1`.
3. Chọn **Mở phiên thực thi**, khởi động sandbox, bấm preset `python3 app.py`.
   Preset chạy lệnh ngay; output thực tế có tổng **55** và chương trình sinh `result.json`.
4. Bấm **Giám sát ở tab khác** để giữ output của console. Chọn workspace demo,
   xem các bước tạo workspace, start và command cùng thời gian/kết quả.
5. Về kho file, đổi `MULTIPLIER = 1` thành `MULTIPLIER = 2`, lưu rồi chạy lại:
   hệ thống tự đẩy thay đổi vào sandbox, tổng trở thành **110**.
6. Về Tổng quan, bấm **Nhận và xem kết quả**: pull thật, sau đó mở `result.json`
   nếu có. Quan sát sự kiện đồng bộ mới ở tab Giám sát.

Workspace tổng hợp dùng để xác minh tại máy đã được đặt lại hệ số 1 và kết quả 55,
còn một sandbox demo chạy với TTL 1 giờ. Có thể tiếp tục dùng hoặc chuẩn bị workspace
mới bằng nút trên giao diện. Dừng sandbox bằng trang Chạy lệnh khi không cần nữa.

## Màn giám sát có gì

- Cập nhật mỗi 3 giây; dừng polling khi tab ẩn. Có tạm dừng và làm mới thủ công.
- Đếm sandbox chạy/tạm dừng và kết quả trong cửa sổ thao tác gần nhất; có cảnh báo
  phiên lệch trạng thái/sandbox không có phiên sở hữu.
- Lọc workspace, kết quả, loại thao tác và tìm kiếm; mặc định 12 sự kiện, có xem thêm.
- Chọn sự kiện để đọc exit code, timeout, thời gian chạy, mã lỗi và mở đúng phiên.
- CPU/bộ nhớ/tiến trình lấy từ API provider cho sandbox đang chạy liên quan; thiếu
  số liệu thì hiển thị thiếu, không gán 0. Số liệu tài nguyên tự cập nhật mỗi 5 giây.
- Tên workspace lấy từ bản ghi tạo workspace và nhãn seed nếu có, nhất quán ở
  Tổng quan, VFS và Sandbox, không cần đổi schema DB.

Nguồn nhật ký là ledger `operations` hiện có: tạo workspace, vòng đời sandbox,
command và sync. Không phải log của mọi HTTP request hoặc mọi thao tác đọc/ghi VFS.
Không lưu stdout/stderr/env vào API giám sát; output xem trực tiếp trong console.
Lệnh timeout/exit khác 0 hiện là không thành công trong nhật ký, dù testcase CI có
thể PASS nếu lỗi đó là kết quả mong đợi của kịch bản.

## Chạy lại

```bash
make web
make image
make run-docker
```

## Kết quả kiểm chứng tại máy

| Phạm vi | Kết quả | Minh chứng |
| --- | --- | --- |
| Autotest backend/MCP | **381/381 PASS**, không fail/error/skip; đủ 131 test bắt buộc | [Summary](evidence/autotest-summary.json) |
| Một luồng HTTP API + Docker thật | **13/13 điều kiện đạt** | [Kết quả từng điều kiện](evidence/api-docker-demo.json) |
| Frontend production | TypeScript và Vite build **PASS**, asset mới trả HTTP 200 | `npm run build` |
| Layout, bàn phím, responsive, ảnh chụp | **Chưa kiểm tra trực quan** do Local browser use đang tắt | Không có ảnh minh chứng UI mới |

Luồng Docker đã kiểm tra: khởi động sandbox, chạy Python ra 55, sửa file và tự
đồng bộ để ra 110, pull/read kết quả, exit 7, timeout, pause/resume, dữ liệu tài
nguyên và ngữ cảnh hoạt động. Đây là 13 điều kiện của một luồng API/Docker,
không phải 13 testcase trình duyệt. Các lỗi exit 7 và timeout được tạo có chủ đích
để xác nhận màn giám sát phân loại đúng.

Các kết quả trên được chạy local trên nhánh `codex/demo-monitoring-ui`, không
phải kết quả CI mới trên GitHub.

Server và dữ liệu dự án hiện đã chạy tại cổng 8000. Các phần build/API được kiểm
chứng tự động; kiểm tra layout, phím Tab, responsive và ảnh chụp thực tế vẫn cần
Browser Use được bật. Không coi build thành công là bằng chứng UI đã được kiểm tra.

Tham chiếu thiết kế: [UX-GUIDE của dự án](../../web/src/styles/UX-GUIDE.md) và
[frontend-design](https://github.com/anthropics/skills/blob/main/skills/frontend-design/SKILL.md).
