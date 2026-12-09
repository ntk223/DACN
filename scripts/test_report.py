"""Read real test artifacts and write a pipeline summary without mixing test categories."""
from __future__ import annotations

import json
import xml.etree.ElementTree as ET
from pathlib import Path


def junit_result(path: Path, required: list[str] | None = None) -> dict:
    cases = list(ET.parse(path).getroot().iter("testcase"))
    counts = {"total": len(cases), "failed": 0, "errors": 0, "skipped": 0}
    seen = set()
    identities = []
    for case in cases:
        name = case.get("name", "")
        seen.add(name.split("[", 1)[0])
        identities.append((case.get("classname"), name))
        for element, key in [("failure", "failed"), ("error", "errors"), ("skipped", "skipped")]:
            counts[key] += case.find(element) is not None
    counts["passed"] = counts["total"] - counts["failed"] - counts["errors"] - counts["skipped"]
    missing = sorted(set(required or []) - seen)
    duplicates = len(identities) - len(set(identities))
    ok = bool(cases) and not any(counts[k] for k in ["failed", "errors", "skipped"])
    return {"status": "PASS" if ok and not missing and not duplicates else "FAIL",
            "category": "platform", **counts, "missing_required": missing, "duplicate_cases": duplicates}


def workload_result(path: Path, minimum: int) -> dict:
    data = json.loads(path.read_text())
    total, passed, failed = data["total"], data["passed"], data["failed"]
    skipped = data.get("skipped", 0)
    cases = data["cases"]
    ok = (total >= minimum and total == passed and failed == skipped == 0 and len(cases) == total
          and all(c["status"] == "PASS" for c in cases) and data["runtime"].get("docker") is True)
    return {"status": "PASS" if ok else "FAIL", "category": "application",
            "total": total, "passed": passed, "failed": failed, "skipped": skipped,
            "http_requests": data.get("http_requests", len(data.get("requests", [])))}


def write_summary(folder: Path, report: dict) -> None:
    stages = report["stages"]
    report["status"] = "PASS" if stages and all(s["status"] == "PASS" for s in stages) else "FAIL"
    totals = {}
    for category in ["platform", "application", "conditions"]:
        metrics = [s["metrics"] for s in stages if s.get("metrics", {}).get("category") == category]
        if metrics:
            totals[category] = {key: sum(m.get(key, 0) for m in metrics)
                                for key in ["total", "passed", "failed", "errors", "skipped"]}
    report["totals_by_category"] = totals
    (folder / "summary.json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n")
    lines = ["# Pipeline kiểm thử Sandbox Kit Clone", "",
             f"- Run: `{report['run_id']}`; suite: `{report['suite']}`.",
             (f"- Commit: `{report['metadata'].get('commit', 'unknown')}`; working tree dirty: "
              f"`{report['metadata'].get('dirty', 'unknown')}`."),
             f"- Kết quả: **{report['status']}**.", "",
             "| Bước | Trạng thái | Số liệu | Log |", "| :--- | :--- | :--- | :--- |"]
    for stage in stages:
        data = stage.get("metrics", {})
        count = f"{data.get('passed', 0)}/{data['total']} passed" if "total" in data else "—"
        log = f"[log]({stage['log']})" if stage.get("log") else "—"
        lines.append(f"| {stage['name']} | {stage['status']} | {count} | {log} |")
    for stage in stages:
        if stage.get("error"):
            lines.append(f"\nLỗi `{stage['name']}`: {stage['error']}\n")
    lines.extend(["", "## Phân loại số liệu", ""])
    labels = {"platform": "Pytest nền tảng", "application": "Test ứng dụng trong sandbox",
              "conditions": "Điều kiện agent E2E"}
    for category, counts in totals.items():
        lines.append(f"- {labels[category]}: **{counts['passed']}/{counts['total']}**; "
                     f"failed={counts['failed']}, errors={counts['errors']}, skipped={counts['skipped']}.")
    lines.extend(["", "Không cộng điều kiện E2E hoặc test ứng dụng vào số pytest nền tảng.",
                  "Một suite riêng không chứng minh toàn bộ pipeline đã đạt. UAT cần người nghiệm thu xác nhận.",
                  "BLOCKED/NOT_RUN ở bước bắt buộc làm kết quả tổng không đạt.",
                  "Chi tiết môi trường, image ID, thời lượng và lỗi: [summary.json](summary.json).", ""])
    (folder / "summary.md").write_text("\n".join(lines), encoding="utf-8")
