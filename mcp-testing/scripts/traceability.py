"""Link each requirement to actual per-run testcase outcomes and existing evidence."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

CATALOG = Path(__file__).resolve().parents[1] / "requirements-map.json"


def write_traceability(folder: Path, report: dict) -> dict:
    raw = CATALOG.read_bytes()
    catalog = json.loads(raw)
    observed = {c["id"]: c for c in report["cases"]}
    rows = []
    for requirement in catalog["requirements"]:
        cases = []
        for test_id in requirement["cases"]:
            case = observed.get(test_id)
            if case is None:
                cases.append({"id": test_id, "status": "NOT_SELECTED", "evidence": None})
                continue
            evidence = case.get("evidence")
            if not evidence or not (folder / evidence).is_file():
                evidence = None
            cases.append({"id": test_id, "status": case["status"], "required": case["required"], "evidence": evidence})
        selected = [c for c in cases if c["status"] != "NOT_SELECTED"]
        statuses = {c["status"] for c in selected}
        status = ("NOT_EXECUTED" if not selected else "ERROR" if "ERROR" in statuses else
                  "FAIL" if "FAIL" in statuses else "SKIPPED" if "SKIPPED" in statuses else "PASS_SELECTED")
        rows.append({**requirement, "status": status, "observations": cases})
    value = {"run_id": report.get("run_id", "not-specified"), "scope": catalog["scope"],
             "catalog_sha256": hashlib.sha256(raw).hexdigest(), "requirements": rows}
    (folder / "traceability.json").write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n")
    (folder / "requirements-map.json").write_bytes(raw)
    lines = ["# Requirement → testcase → evidence", "", catalog["scope"], "",
             "| Requirement | Result in this run | Observed cases |", "| :--- | :--- | :--- |"]
    for row in rows:
        evidence = ", ".join((f"[{c['id']}]({c['evidence']})" if c["evidence"] else c["id"]) + ": " + c["status"]
                             for c in row["observations"] if c["status"] != "NOT_SELECTED")
        lines.append(f"| {row['id']} | {row['status']} | {evidence or 'Not executed in this suite'} |")
    (folder / "traceability.md").write_text("\n".join(lines) + "\n")
    return {"json": "traceability.json", "markdown": "traceability.md", "catalog_sha256": value["catalog_sha256"]}
