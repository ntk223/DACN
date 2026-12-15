"""Run frozen OpenCode cases against three isolated real-backend mutants; never edit expected results."""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
from pathlib import Path
from xml.etree import ElementTree as ET

from generate_report import Redactor
from spec_suite import digest, encoded, verify_pack

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
MUTANTS = ("unicode_loss", "empty_newline", "shared_workspace")


def mutation_killed(report: dict, case_id: str) -> bool:
    cases = report.get("cases", [])
    if report.get("exit_code") != 1 or len(cases) != 1 or cases[0].get("id") != case_id:
        return False
    case = cases[0]
    assertions = case.get("assertions", [])
    failures = [a for a in assertions if not a["passed"]]
    # Missing tools, model/provider errors, bad arguments and cleanup failures are not mutant kills.
    return bool(case.get("status") == "FAIL" and not case.get("cleanup_error") and failures
                and any(a["name"] == "exact tool order and count" and a["passed"] for a in assertions)
                and all(a.get("error_category") == "mcp" and a["name"].endswith(" output") for a in failures))


def selected_cases(pack: Path) -> dict:
    design = json.loads((pack / "design.json").read_text())["cases"]
    return {
        "unicode_loss": next(c["id"] for c in design if c["property"] == "roundtrip" and c["inputs"]["content"]),
        "empty_newline": next(c["id"] for c in design if c["property"] == "roundtrip" and not c["inputs"]["content"]),
        "shared_workspace": next(c["id"] for c in design if c["property"] == "isolation"),
    }


def cleanup(folder: Path) -> list[str]:
    errors = []
    for name in MUTANTS:
        deployment = folder / name / "deployment"
        if not (deployment / "state.json").exists():
            continue
        try:
            result = subprocess.run([sys.executable, str(HERE / "local_gateway.py"), "stop", "--output-dir", str(deployment)],
                                    cwd=ROOT, capture_output=True, text=True, timeout=60, check=False)
            if result.returncode:
                errors.append(name + ": cleanup failed; inspect cleanup.json")
        except (OSError, subprocess.SubprocessError):
            errors.append(name + ": cleanup could not finish")
    return errors


def write_report(folder: Path, report: dict, redactor: Redactor):
    (folder / "report.json").write_bytes(encoded(redactor.clean(report)))
    lines = ["# Specification-based backend mutation checks", "", f"Status: **{report['status']}**", "",
             "These are real storage-behavior mutants executed through native OpenCode/MCP, not edited trace fixtures.",
             "A kill requires the same frozen case to PASS on the original gateway and fail only MCP output assertions on the mutant.",
             "Agent/provider failures do not count as kills. This is a targeted three-mutant check, not a global mutation score.",
             "", "| Mutant | Case | Result |", "| :--- | :--- | :--- |"]
    infrastructure_error = bool(report.get("error") or report.get("cleanup_errors"))
    suite = ET.Element("testsuite", name="spec-backend-mutants", tests=str(len(report["mutants"]) + infrastructure_error),
                       failures=str(sum(m["status"] != "KILLED" for m in report["mutants"]) + infrastructure_error))
    for mutant in report["mutants"]:
        lines.append(f"| {mutant['name']} | {mutant['case_id']} | {mutant['status']} |")
        node = ET.SubElement(suite, "testcase", name=mutant["name"], classname="spec.backend.mutation")
        if mutant["status"] != "KILLED":
            ET.SubElement(node, "failure", message=mutant.get("error", mutant["status"]))
    if report.get("error"):
        lines += ["", redactor.text(report["error"])]
    if infrastructure_error:
        node = ET.SubElement(suite, "testcase", name="infrastructure", classname="spec.backend.mutation")
        ET.SubElement(node, "failure", message="Campaign infrastructure/cleanup failed; inspect report.json")
    (folder / "summary.md").write_text("\n".join(lines) + "\n")
    ET.ElementTree(suite).write(folder / "junit.xml", encoding="unicode", xml_declaration=True)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["run", "cleanup"])
    parser.add_argument("--pack", type=Path)
    parser.add_argument("--baseline-report", type=Path)
    parser.add_argument("--output-dir", type=Path, required=True)
    args = parser.parse_args(argv)
    folder = args.output_dir.resolve()
    if args.action == "cleanup":
        return 2 if cleanup(folder) else 0
    if not args.pack or not args.baseline_report:
        parser.error("run requires --pack and --baseline-report")
    folder.mkdir(parents=True, exist_ok=False)
    report = {"status": "ERROR", "mutants": [], "scope": "Three targeted backend mutants; native OpenCode/MCP execution"}
    redactor = Redactor([os.environ.get("LLM_API_KEY"), os.environ.get("MCP_ACCESS_TOKEN")])
    code = 2
    try:
        pack = args.pack.resolve()
        verify_pack(pack)
        before = digest((pack / "manifest.json").read_bytes())
        baseline = json.loads(args.baseline_report.read_text())
        ids = selected_cases(pack)
        design_ids = {c["id"] for c in json.loads((pack / "design.json").read_text())["cases"]}
        if (baseline.get("exit_code") != 0 or baseline.get("test_design", {}).get("manifest_sha256") != before
                or {c["id"] for c in baseline["cases"]} != design_ids
                or not all(c["status"] == "PASS" for c in baseline["cases"])):
            raise ValueError("Need a complete passing native-agent baseline for this exact frozen pack")
        report.update(manifest_sha256=before, baseline_run_id=baseline["run_id"])
        for name in MUTANTS:
            case_id = ids[name]
            print("RUN backend mutant " + name + " using " + case_id, flush=True)
            work = folder / name
            work.mkdir()
            deployment = work / "deployment"
            item = {"name": name, "case_id": case_id, "status": "ERROR"}
            report["mutants"].append(item)
            with (work / "campaign.log").open("w") as log:
                try:
                    subprocess.run([sys.executable, str(HERE / "local_gateway.py"), "start", "--output-dir",
                                    str(deployment), "--mutation", name], cwd=ROOT,
                                   stdout=log, stderr=subprocess.STDOUT, timeout=90, check=True)
                    endpoints = json.loads((deployment / "endpoints.json").read_text())
                    env = dict(os.environ, MCP_SERVER_URL=endpoints["mcp_server_url"],
                               MCP_HEALTH_URL=endpoints["mcp_health_url"], MCP_ENVIRONMENT="local",
                               MCP_ALLOWED_HOSTS="127.0.0.1,localhost")
                    result = subprocess.run([sys.executable, str(HERE / "run_tests.py"), "--scenario-pack", str(pack),
                                             "--case", case_id, "--output-dir", str(work / "agent")],
                                            cwd=ROOT, env=env, stdout=log, stderr=subprocess.STDOUT, timeout=360, check=False)
                    observed = json.loads((work / "agent/report.json").read_text())
                    killed = result.returncode == 1 and mutation_killed(observed, case_id)
                    item.update(status="KILLED" if killed else "NOT_CONFIRMED", runner_exit_code=result.returncode,
                                failed_assertions=[a for a in observed["cases"][0].get("assertions", []) if not a["passed"]])
                finally:
                    subprocess.run([sys.executable, str(HERE / "local_gateway.py"), "stop", "--output-dir", str(deployment)],
                                   cwd=ROOT, stdout=log, stderr=subprocess.STDOUT, timeout=60, check=True)
            write_report(folder, report, redactor)
        verify_pack(pack)
        if digest((pack / "manifest.json").read_bytes()) != before:
            raise ValueError("Frozen expectations changed during mutation campaign")
        code = 0 if len(report["mutants"]) == 3 and all(m["status"] == "KILLED" for m in report["mutants"]) else 1
        report["status"] = "PASS" if code == 0 else "FAIL"
    except (OSError, ValueError, KeyError, TypeError, subprocess.SubprocessError) as exc:
        report.update(status="ERROR", error=redactor.text(str(exc)))
    finally:
        errors = cleanup(folder)
        if errors:
            report.update(status="ERROR", cleanup_errors=errors)
            code = 2
        report["exit_code"] = code
        write_report(folder, report, redactor)
    print(report["status"] + ": " + str(folder / "summary.md"), flush=True)
    return code


if __name__ == "__main__":
    raise SystemExit(main())
