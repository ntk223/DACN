"""Generate readable test scenarios and required-test gates from the reviewed catalog."""
from __future__ import annotations

import argparse
import ast
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CATALOG = ROOT / "docs/testing/test-scenarios.json"


def symbol_exists(reference: str) -> bool:
    path, symbol = reference.split("::", 1)
    file = ROOT / path
    if not file.is_file():
        return False
    tree = ast.parse(file.read_text())
    return any(isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name == symbol
               for node in ast.walk(tree))


def render(catalog: dict) -> tuple[str, dict]:
    scenarios = catalog["scenarios"]
    ids = [case["id"] for case in scenarios]
    if len(ids) != len(set(ids)):
        raise ValueError("Scenario IDs must be unique")
    required = {"core": set(), "integration": set()}
    for case in scenarios:
        if case["job"] not in catalog["jobs"]:
            raise ValueError(f"Unknown job in {case['id']}")
        for field in ["preconditions", "steps", "expected"]:
            if not case[field] or not all(isinstance(value, str) and value for value in case[field]):
                raise ValueError(f"Missing {field}: {case['id']}")
        if case["automation_status"] not in ("implemented", "planned"):
            raise ValueError(f"Invalid implementation status: {case['id']}")
        for ref in case["test_refs"] + case["runner_refs"]:
            if not symbol_exists(ref):
                raise ValueError(f"Referenced symbol does not exist: {ref}")
        for ref in case["test_refs"]:
            path, name = ref.split("::", 1)
            if path == "tests/test_admin_ui.py":
                raise ValueError("UI tests are outside the current scope")
            docker = path == "tests/test_docker_provider.py"
            if docker != (case["job"] == "integration"):
                raise ValueError(f"Test is mapped to the wrong workflow job: {ref}")
            if case["required"]:
                if case["automation_status"] != "implemented":
                    raise ValueError("Planned scenarios cannot be required automated gates")
                group = "core" if case["job"] == "autotest" else "integration"
                required[group].add(name)

    baseline = catalog["baseline"]
    lines = ["# Kịch bản kiểm thử backend/MCP", "",
             f"Cập nhật: **{catalog['updated_on']}**. Nguồn chuẩn: [test-scenarios.json](test-scenarios.json).", "",
             "## Phạm vi và cách đọc", "",
             "- Luồng CI trên main: **Autotest → Integration test → MCP regression không LLM → OpenCode MCP testing → Specification-based agent regression → System quality gate**; hai job agent cần API key trong GitHub Secrets.",
             "- PR/nhánh khác chạy ba tầng xác định và quality gate; workflow OpenCode MCP testing cũng hỗ trợ chạy thủ công trên main.",
             "- Chưa kiểm thử giao diện; không yêu cầu click, nhập liệu hoặc xác nhận trên browser.",
             "- MCP là kênh chức năng chính; upload/download lớn dùng HTTP. Verifier được đối chiếu DB/Docker/VFS.",
             "- Build frontend là kiểm tra biên dịch; không tính thành kịch bản UI.",
             "- Một kịch bản bên dưới có thể bao phủ nhiều pytest/parameter. Không cộng số nhóm thành số test case.",
             "- Đã tự động hóa chỉ mô tả mã hiện có, không phải kết quả mới chạy ở lần sinh tài liệu này.", "",
             "| Nhóm | Phạm vi | Số liệu tham chiếu |", "| :--- | :--- | :--- |",
             f"| Autotest | Backend không cần Docker | {baseline['autotest_pytest']} pytest |",
             f"| Integration test | Docker/MCP | {baseline['integration_pytest']} pytest |",
             f"| Workload trong Integration test | Express / Python API | {baseline['express_tests']} / {baseline['python_api_tests']} test ứng dụng |",
             f"| Agent E2E riêng | Một luồng Codex thật đã có | {baseline['agent_conditions']} điều kiện verifier |", "",
             f"[Mốc CI hai job đã thành công]({baseline['ci_run_url']}); commit `{baseline['reference_commit'][:7]}`.",
             "232 pytest nền tảng = 223 + 9. Không cộng 22/88 test ứng dụng hoặc 12 điều kiện agent vào số này.", "",
             "## Chuẩn bị và bằng chứng chung", "",
             "1. Cài môi trường khóa: `uv sync --frozen --extra test --extra docker`.",
             "2. Autotest: `python scripts/verify.py --suite autotest`; Integration: `python scripts/verify.py --suite integration`.",
             "3. Mỗi run dùng workspace/database/cổng riêng. Runner quản lý gateway và cleanup; thao tác lỗi chỉ tác động tài nguyên test.",
             "4. Test bắt buộc fail/error/skip/thiếu minh chứng → job không đạt. HTTP lỗi đúng kỳ vọng vẫn là test PASS.",
             "5. Giữ summary, JUnit, stdout/stderr và tool trace; metadata có commit, image ID và source hash.", "",
             "## Danh mục", "", "| Mã | Job | Kịch bản | Tự động hóa |", "| :--- | :--- | :--- | :--- |"]
    for case in scenarios:
        label = "Đã có" if case["automation_status"] == "implemented" else "Cần bổ sung"
        lines.append(f"| {case['id']} | {catalog['jobs'][case['job']]['label']} | {case['title']} | {label} |")
    for job, info in catalog["jobs"].items():
        lines.extend(["", f"## {info['label']}", "", info["description"], ""])
        for case in scenarios:
            if case["job"] != job:
                continue
            label = "Đã có mã tự động hóa" if case["automation_status"] == "implemented" else "Kế hoạch, chưa có runner/verifier chuyên biệt"
            lines.extend([f"### {case['id']} — {case['title']}", "", f"**Trạng thái:** {label}.", "",
                          "**Điều kiện:** " + " ".join(case["preconditions"]), "", "**Bước chạy:**", ""])
            lines.extend(f"{n}. {step}" for n, step in enumerate(case["steps"], 1))
            lines.extend(["", "**Kỳ vọng:**", ""])
            lines.extend(f"- {expected}" for expected in case["expected"])
            refs = case["test_refs"] + case["runner_refs"]
            if refs:
                lines.extend(["", "**Ánh xạ mã:**", ""])
                for ref in refs:
                    path, symbol = ref.split("::", 1)
                    lines.append(f"- [{path}](../../{path}) — `{symbol}`.")
            lines.extend(["", f"**Minh chứng khi chạy:** `{case['evidence']}`.", ""])
    lines.extend(["## Chưa nằm trong kết luận đạt", "",
                  "- Các nhóm còn planned: " + ", ".join(case["id"] for case in scenarios if case["automation_status"] == "planned") + ". Không tự gắn PASS cho kịch bản chưa chạy.",
                  "- Upload đúng 50 MB còn cần bổ sung; test blob/upload 33 MiB không thay thế tiêu chí này.",
                  "- Quét orphan định kỳ theo tuổi chưa được chứng minh đủ mọi nhánh trên Docker; AT-12 là FakeProvider, IT-05 là dọn theo yêu cầu.",
                  "- Restart API Python trong IT-11 không tương đương restart Manager/gateway hoặc mất host.",
                  "- Chưa tuyên bố đủ ma trận case chuẩn trên cả FakeProvider/Docker; đối chiếu [test-matrix.md](test-matrix.md).", "",
                  "## Duy trì danh mục", "",
                  "Sửa JSON rồi chạy `python scripts/generate_test_scenarios.py`. Dùng `--check` để xác nhận tài liệu/gate không lệch và các test/function tham chiếu còn tồn tại.",
                  "Gate [required-tests.json](required-tests.json) được sinh từ các test đại diện đã tự động hóa; không biến scenario dự kiến thành gate PASS giả.", ""])
    return "\n".join(lines), {group: sorted(names) for group, names in required.items()}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    catalog = json.loads(CATALOG.read_text())
    markdown, required = render(catalog)
    outputs = {ROOT / "docs/testing/test-scenarios.md": markdown,
               ROOT / "docs/testing/required-tests.json": json.dumps(required, ensure_ascii=False, indent=2) + "\n"}
    for path, content in outputs.items():
        if args.check:
            if not path.exists() or path.read_text() != content:
                raise SystemExit(f"Outdated generated file: {path.relative_to(ROOT)}")
        else:
            path.write_text(content, encoding="utf-8")
    print(f"Validated {len(catalog['scenarios'])} scenarios; required core={len(required['core'])}, "
          f"Docker={len(required['integration'])}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
