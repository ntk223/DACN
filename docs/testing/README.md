# Pipeline kiểm thử hệ thống

Pipeline v1 có cùng lệnh local/CI, môi trường khóa bằng `uv.lock`, integration Docker
thật, hai workload mẫu và báo cáo phân loại. Agent E2E chạy riêng; UAT dùng checklist
để người nghiệm thu xác nhận. Đây chưa phải công cụ nghiệm thu tự động toàn bộ A1–A7.

**Phạm vi hiện tại: backend/MCP, chưa kiểm thử giao diện.** Pipeline và `make test`
loại `tests/test_admin_ui.py` khỏi collection; không đánh dấu skip để che kết quả.
Vẫn giữ các test REST API quản trị trong `test_admin_vfs.py` và `test_sandbox_admin.py`
vì đây là kiểm thử backend. Build TypeScript/Vite là kiểm tra biên dịch, không chạy test UI.

## 1. Chạy từ máy sạch

Yêu cầu: Linux, Python 3.12, uv 0.12.5, Node/npm 22, Docker daemon. Cho phép truy cập
PyPI, npm, nodejs.org và registry/image cần cho Docker build. Không cần mở gateway trước.

```bash
uv sync --frozen --extra test --extra docker
uv run --frozen --extra test --extra docker make verify
```

Hoặc dùng môi trường đã cài:

```bash
make verify PYTHON=.venv/bin/python
```

`make verify` không tự cài package vào Python hệ thống. Phải chạy bước cài dependency
trước. `uv.lock` chứa phiên bản và hash đã resolve; thay dependency phải cập nhật lockfile
có chủ đích bằng `uv lock`, rồi kiểm chứng lại.
Workload Python cài từ `requirements.lock` với `--require-hashes`; Express dùng
`package-lock.json`/`npm ci` và Node 22.23.5 có kiểm tra SHA-256.

## 2. Các bước chạy

| Bước | Nội dung | Điều kiện đạt |
| :--- | :--- | :--- |
| quality | Ruff; npm ci; TypeScript và Vite build | Mọi lệnh exit 0 |
| core | Pytest không gắn marker docker, loại file test UI | Không fail/error/skip; có các test bắt buộc |
| docker | Kiểm tra daemon và build image từ source | Docker dùng được, có image ID |
| integration | Test Docker + HTTP MCP E2E + recovery | Không fail/error/skip; đủ test bắt buộc |
| gateway | Mở gateway Docker riêng, chờ health | Server sẵn sàng trong 30 giây |
| express | Ghi/cài/chạy/test ứng dụng Express trong sandbox | 22 test HTTP đạt, file về VFS sau stop |
| python_api | FastAPI/SQLite: CRUD, validation, concurrency, restart | 88 kịch bản HTTP đạt, báo cáo còn sau stop |
| cleanup | Tắt gateway, dọn đúng tài nguyên sở hữu | Cleanup không lỗi |

`core` gồm unit, FakeProvider và một số integration nội bộ/HTTP không cần Docker;
không gọi toàn bộ nhóm này là unit test. `integration` là nhóm có marker `docker`.
Test HTTP MCP SDK đã nằm trong nhóm integration, không chạy thêm bản trùng để cộng số.

Nếu bước bắt buộc lỗi, bước sau ghi `NOT_RUN`, cleanup vẫn chạy. Thiếu Docker/image
ghi `BLOCKED`, pipeline trả mã khác 0. `--strict-infrastructure` và bộ đọc JUnit đều
không cho phép test skip hoặc thiếu test bắt buộc được tính PASS.
Danh sách test đại diện bắt buộc: [required-tests.json](required-tests.json).

## 3. Chạy từng phần

```bash
python scripts/verify.py --suite quality
python scripts/verify.py --suite autotest
python scripts/verify.py --suite core
python scripts/verify.py --suite integration
python scripts/verify.py --suite all --output-dir artifacts/my-new-run
```

`--suite core` chỉ chạy backend, không cần build frontend hoặc mở trình duyệt.
`--suite integration` tự build image và mở gateway riêng, không phụ thuộc server đang chạy.
Thư mục output phải chưa tồn tại để không trộn bằng chứng giữa các lần chạy.

Sau khi đã build image, có thể dùng `--no-build-image` để chạy lại bằng đúng image đang có.
Image ID luôn được ghi trong metadata. Có thể truyền `--image <name:tag>`.

Kiểm chứng một điều kiện hạ tầng bị thiếu làm pipeline đỏ:

```bash
python scripts/verify.py --suite integration --no-build-image \
  --image sandbox-kit/intentionally-missing:verification
```

Kỳ vọng: exit khác 0, docker `BLOCKED`, các test sau `NOT_RUN`. Đây là lượt kiểm chứng
có chủ đích; không tính thành test nền tảng mới.

## 4. Báo cáo và tính đúng của số liệu

Mỗi run lưu dưới `artifacts/<run-id>/`, đã được gitignore:

```text
summary.md, summary.json       # kết quả tổng, stage, commit, runtime và image ID
source-manifest.json          # hash source/lockfile, xác định cả working tree chưa commit
logs/*.log                   # lệnh thực tế, stdout/stderr và traceback
core/pytest.xml              # JUnit core
integration/pytest.xml       # JUnit Docker
integration/mcp-e2e/          # bằng chứng E2E SDK; không cộng vào số pytest lần nữa
express/                     # test-results, log HTTP/test, tool-calls
python_api/                  # 88 kịch bản, từng HTTP request, tool-calls và server log
gateway/server.log           # gateway riêng của pipeline
agent/                       # chỉ có khi chọn chạy agent
```

Trạng thái tổng chỉ PASS khi mọi stage được chọn đều PASS. Chạy một suite riêng
không tương đương chạy toàn pipeline. Báo cáo giữ riêng số pytest nền tảng,
test ứng dụng và các điều kiện kiểm chứng agent E2E.
Log tool có thể lớn vì giữ source/response; không ghi credential vào request test.
Workflow loại thư mục database/tmp khỏi artifact upload.

Mỗi run dùng cổng còn trống và database riêng. Quét orphan toàn daemon bị tắt trong
gateway test; các test orphan riêng chỉ xử lý tài nguyên tự tạo. Khi test lỗi/timeout,
runner đọc sổ session của run để dọn đúng label, không xóa container của người dùng.
Helper container Docker cũng mang label session để dọn có phạm vi.

## 5. Agent E2E

```bash
uv run --frozen --extra test --extra docker make verify-agent
# hoặc chạy toàn bộ rồi thêm agent
python scripts/verify.py --agent
```

Máy chạy phải có Codex CLI đã đăng nhập. Agent thật gọi MCP để tạo workspace,
ghi mã, chạy lần đầu ra 55, sửa mã/chạy lại ra 110, pull và đọc file sau stop.
Verifier kiểm tra 12 điều kiện bằng code; không lấy lời agent báo thành công làm PASS.
Không có account/CLI thì không chạy thay bằng SDK và báo là agent đã đạt.

Workflow agent chỉ chạy thủ công trên `main`, với self-hosted runner mang label
`sandbox-kit-agent`. Chủ runner phải cài Docker/uv/Python/Codex và cấu hình tài khoản
hợp lệ trước; không đưa credential cá nhân vào repository hoặc artifact.
Không kích hoạt job này trên PR chứa mã chưa tin cậy. Chưa có runner thì workflow
sẽ chờ runner; local `make verify-agent` vẫn dùng được khi đáp ứng điều kiện.

## 6. GitHub Actions

- [test.yml](../../.github/workflows/test.yml): PR/push/chạy thủ công → môi trường khóa
  → hai job riêng **Autotest → Integration test**.
  Autotest chạy Ruff/build và backend không cần Docker; khi đạt mới chạy Integration test
  trên runner mới, tự build image, kiểm tra MCP/Docker và hai workload Express/Python.
  Mỗi job có summary và artifact riêng (`autotest-*`, `integration-test-*`), upload cả khi lỗi.
- [agent-e2e.yml](../../.github/workflows/agent-e2e.yml): agent riêng, chạy thủ công.
- Workflow chỉ có quyền `contents: read`; upload artifact không thay đổi exit status của test.
- Nếu bootstrap dependency lỗi trước khi runner bắt đầu, xem log bước bootstrap;
  workflow không tuyên bố PASS chỉ vì chưa có summary.

Các workflow cần được commit/push lên GitHub mới có thể chạy trên GitHub Actions.
Kiểm chứng local không phải bằng chứng workflow đã xanh trên GitHub.

Tham khảo [workflow syntax](https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-syntax)
và [upload-artifact](https://github.com/actions/upload-artifact).

## 7. UAT

Dùng [checklist UAT](uat-checklist.md) và [ma trận kiểm chứng](test-matrix.md).
Trước buổi demo, chọn đúng commit/image, chạy pipeline và agent, đính kèm báo cáo.
Người nghiệm thu tự xác nhận từng yêu cầu; không tự đánh dấu UAT PASS từ số pytest.
Các mục quan sát UI trong checklist UAT được hoãn theo phạm vi hiện tại.
Những tiêu chí chưa có test đủ mức (ví dụ upload đúng 50 MB, scheduler orphan đầy đủ
trên Docker) được ghi rõ thay vì coi là đã hoàn tất.
