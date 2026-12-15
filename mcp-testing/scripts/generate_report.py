"""Serialize sanitized deterministic results for CI; model PASS claims are never used."""
from __future__ import annotations

import json
import re
from pathlib import Path
from xml.etree.ElementTree import Element, SubElement, tostring


class Redactor:
    def __init__(self, secrets=()):
        self.secrets = sorted({value for value in secrets if value}, key=len, reverse=True)

    def text(self, value: str) -> str:
        for secret in self.secrets:
            value = value.replace(secret, "[REDACTED]")
        value = re.sub(r"(?i)\bBearer\s+[^\s\"\\]+", "Bearer [REDACTED]", value)
        return value

    def clean(self, value):
        if isinstance(value, dict):
            return {key: "[REDACTED]" if re.search(r"(?i)(api.?key|access.?token|authorization|password|secret)", key)
                    else self.clean(item) for key, item in value.items()}
        if isinstance(value, list):
            return [self.clean(item) for item in value]
        return self.text(value) if isinstance(value, str) else value


def write_reports(folder: Path, report: dict, redactor: Redactor) -> None:
    from traceability import write_traceability
    report = redactor.clean(report)
    report["traceability"] = write_traceability(folder, report)
    cases = report["cases"]
    counts = {"total": len(cases), "passed": sum(c["status"] == "PASS" for c in cases),
              "failed": sum(c["status"] == "FAIL" for c in cases),
              "skipped": sum(c["status"] == "SKIPPED" for c in cases),
              "errors": sum(c["status"] == "ERROR" for c in cases)}
    report["counts"] = counts
    (folder / "report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n")
    suite = Element("testsuite", name="OpenCode MCP testing", tests=str(len(cases)),
                    failures=str(counts["failed"]), errors=str(counts["errors"]),
                    skipped=str(counts["skipped"]), time=str(report.get("duration_seconds", 0)))
    for case in cases:
        test = SubElement(suite, "testcase", name=case["id"], classname=case["category"],
                          time=str(case.get("duration_seconds", 0)))
        if case["status"] == "SKIPPED":
            SubElement(test, "skipped", message=case.get("error", "conditional case"))
        elif case["status"] in {"FAIL", "ERROR"}:
            failure = SubElement(test, "failure" if case["status"] == "FAIL" else "error",
                                 type=case.get("error_category", "unknown"), message=case.get("error", "assertions failed"))
            failure.text = json.dumps(case.get("assertions", []), ensure_ascii=False)
        SubElement(test, "system-out").text = json.dumps({"required": case["required"],
            "tool_calls": case.get("tool_calls", []), "evidence": case.get("evidence")}, ensure_ascii=False)
    (folder / "junit.xml").write_text(tostring(suite, encoding="unicode") + "\n")
    lines = ["# OpenCode MCP testing", "", f"- Status: **{report['status']}**; exit code: **{report['exit_code']}**",
             f"- Cases: {counts['total']}; PASS {counts['passed']}; FAIL {counts['failed']}; ERROR {counts['errors']}; SKIPPED {counts['skipped']}",
             f"- Duration: {report.get('duration_seconds', 0)}s; model: `{report.get('model', 'not configured')}`",
             "", "| Case | Category | Required | Result | Detail |", "| :--- | :--- | :--- | :--- | :--- |"]
    for case in cases:
        detail = case.get("error", "").replace("|", "\\|").replace("\n", " ")[:250]
        lines.append(f"| {case['id']} | {case['category']} | {case['required']} | {case['status']} | {detail} |")
    lines.extend(["", "Assertions compare actual OpenCode tool events against immutable scenarios.",
                  "Skipped optional cases are not coverage. Automated acceptance supports, and does not replace, UAT.",
                  "Details: [JSON](report.json), [JUnit](junit.xml), [requirement traceability](traceability.md)."])
    if report.get("infrastructure_error"):
        lines.extend(["", report["infrastructure_error"]])
    (folder / "summary.md").write_text("\n".join(lines) + "\n")
