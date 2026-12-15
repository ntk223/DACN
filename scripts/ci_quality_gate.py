"""Fail closed on required GitHub job outcomes, including missing/skipped/cancelled jobs."""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path

JOBS = {"autotest", "integration", "mcp_regression", "agent", "spec"}


def evaluate(needs, ref, event):
    agent_required = ref == "refs/heads/main" and event in {"push", "workflow_dispatch"}
    expected = {job: "success" if agent_required or job not in {"agent", "spec"} else "skipped" for job in JOBS}
    rows = [{"job": job, "expected": expected[job], "actual": needs.get(job, {}).get("result", "missing")}
            for job in sorted(JOBS)]
    passed = set(needs) == JOBS and all(r["actual"] == r["expected"] for r in rows)
    return {"status": "PASS" if passed else "FAIL", "ref": ref, "event": event,
            "agent_required": agent_required, "unexpected_jobs": sorted(set(needs) - JOBS), "jobs": rows}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", required=True, type=Path)
    args = parser.parse_args(argv)
    args.output_dir.mkdir(parents=True, exist_ok=False)
    try:
        needs = json.loads(os.environ["CI_JOB_RESULTS"])
        if not isinstance(needs, dict) or any(not isinstance(v, dict) for v in needs.values()):
            raise ValueError("Job outcomes must be objects")
        report = evaluate(needs, os.environ["GITHUB_REF"], os.environ["GITHUB_EVENT_NAME"])
    except (KeyError, ValueError, TypeError) as exc:
        report = {"status": "FAIL", "error": str(exc), "jobs": []}
    (args.output_dir / "report.json").write_text(json.dumps(report, indent=2) + "\n")
    lines = ["# System quality gate", "", "Status: **" + report["status"] + "**", "",
             "| Job | Expected | Actual |", "| :--- | :--- | :--- |"]
    lines.extend(f"| {r['job']} | {r['expected']} | {r['actual']} |" for r in report["jobs"])
    if report.get("error"):
        lines.extend(["", report["error"]])
    (args.output_dir / "summary.md").write_text("\n".join(lines) + "\n")
    print(report["status"])
    return 0 if report["status"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
