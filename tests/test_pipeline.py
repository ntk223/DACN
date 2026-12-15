"""Regression tests for false-green reports, command failures and workflow wiring."""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from test_report import junit_result, workload_result, write_summary
from verify import Pipeline


@pytest.mark.parametrize("case,required", [
    ("", []),
    ('<testcase name="a"><skipped/></testcase>', []),
    ('<testcase name="a"><failure/></testcase>', []),
    ('<testcase name="a"><error/></testcase>', []),
    ('<testcase name="a"/>', ["required_test"]),
    ('<testcase name="a"/><testcase name="a"/>', []),
])
def test_junit_rejects_incomplete_evidence(tmp_path, case, required):
    path = tmp_path / "pytest.xml"
    path.write_text(f"<testsuites><testsuite>{case}</testsuite></testsuites>")
    assert junit_result(path, required)["status"] == "FAIL"


def test_junit_accepts_parameterized_required_test(tmp_path):
    path = tmp_path / "pytest.xml"
    path.write_text('<testsuite><testcase name="required_test[first]"/> if text is ignored '
                    '<testcase name="required_test[second]"/></testsuite>')
    result = junit_result(path, ["required_test"])
    assert result["status"] == "PASS" and result["passed"] == 2


@pytest.mark.parametrize("changes", [
    {"passed": 0}, {"total": 0}, {"skipped": 1}, {"runtime": {"docker": False}},
    {"cases": [{"status": "FAIL"}]},
])
def test_workload_rejects_false_pass(tmp_path, changes):
    data = {"total": 1, "passed": 1, "failed": 0, "runtime": {"docker": True},
            "cases": [{"status": "PASS"}]}
    data.update(changes)
    path = tmp_path / "workload.json"
    path.write_text(json.dumps(data))
    assert workload_result(path, 1)["status"] == "FAIL"


def test_summary_keeps_application_and_platform_counts_separate(tmp_path):
    stages = [{"name": category, "status": "PASS", "metrics": {
        "category": category, "total": n, "passed": n}} for category, n in
        [("platform", 10), ("application", 22), ("conditions", 12)]]
    report = {"run_id": "run", "suite": "all", "metadata": {}, "stages": stages}
    write_summary(tmp_path, report)
    assert report["status"] == "PASS"
    assert report["totals_by_category"]["platform"]["total"] == 10
    stages.append({"name": "infrastructure", "status": "BLOCKED"})
    write_summary(tmp_path, report)
    assert report["status"] == "FAIL"


def test_command_failure_is_preserved_and_blocks_next_stage(tmp_path):
    args = argparse.Namespace(output_dir=tmp_path / "run", image="unused", suite="quality")
    pipeline = Pipeline(args)
    sentinel = tmp_path / "must-not-exist"
    pipeline.stage("intentional_failure", lambda: pipeline.command([sys.executable, "-c", "raise SystemExit(7)"]))
    pipeline.stage("must_not_run", lambda: sentinel.touch())
    assert pipeline.report["status"] == "FAIL"
    assert pipeline.report["stages"][0]["status"] == "FAIL"
    assert pipeline.report["stages"][1]["status"] == "NOT_RUN"
    assert not sentinel.exists()
    assert (pipeline.folder / "logs/intentional_failure.log").exists()


def test_strict_hook_changes_skipped_success_to_failure(tmp_path):
    skipped = tmp_path / "test_deliberate_skip.py"
    skipped.write_text("import pytest\ndef test_skip(): pytest.skip('intentional verification')\n")
    code = ("import sys; sys.path.insert(0, sys.argv[1]); import conftest, pytest; "
            "raise SystemExit(pytest.main([sys.argv[2], '-q', '--strict-infrastructure'], plugins=[conftest]))")
    result = subprocess.run([sys.executable, "-c", code, str(ROOT / "tests"), str(skipped)],
                            cwd=tmp_path, capture_output=True, text=True, timeout=30, check=False)
    assert result.returncode == 1, result.stdout + result.stderr
    assert "STRICT:" in result.stdout and "1 skipped" in result.stdout


def test_workflows_upload_logs_even_on_failure():
    for name in ["test.yml", "agent-e2e.yml"]:
        doc = yaml.safe_load((ROOT / ".github/workflows" / name).read_text())
        assert doc["permissions"] == {"contents": "read"}
        for job in doc["jobs"].values():
            if "uses" in job:  # Reusable workflow owns its reporting/upload steps.
                continue
            uploads = [step for step in job["steps"] if step.get("uses", "").startswith("actions/upload-artifact@")]
            assert uploads and all(step.get("if") == "always()" for step in uploads)
    system = yaml.safe_load((ROOT / ".github/workflows/test.yml").read_text())
    assert set(system["jobs"]) == {"autotest", "integration", "mcp_regression", "agent", "spec", "quality_gate"}
    assert system["jobs"]["spec"]["needs"] == "agent"
    autotest, integration = system["jobs"]["autotest"], system["jobs"]["integration"]
    assert integration["needs"] == "autotest"
    assert any("--suite autotest" in step.get("run", "") for step in autotest["steps"])
    assert any("--suite integration" in step.get("run", "") for step in integration["steps"])
    names = [step["with"]["name"] for job in [autotest, integration] for step in job["steps"]
             if step.get("uses", "").startswith("actions/upload-artifact@")]
    assert len(names) == len(set(names)) == 2
    agent = yaml.safe_load((ROOT / ".github/workflows/agent-e2e.yml").read_text())
    assert system["jobs"]["agent"]["needs"] == "mcp_regression"
    assert system["jobs"]["agent"]["uses"] == "./.github/workflows/agent-e2e.yml"
    assert "refs/heads/main" in system["jobs"]["agent"]["if"]
    assert "pull_request" in system["jobs"]["agent"]["if"]
    assert agent["jobs"]["agent"]["runs-on"] == "ubuntu-24.04"
    assert "refs/heads/main" in agent["jobs"]["agent"]["if"]
    steps = agent["jobs"]["agent"]["steps"]
    assert any("@opencode/cli@2.4.5" in step.get("run", "") for step in steps)
    deploy_index = next(i for i, step in enumerate(steps) if step.get("id") == "deploy")
    run_index = next(i for i, step in enumerate(steps) if "mcp-testing/scripts/run_tests.py" in step.get("run", ""))
    assert deploy_index < run_index
    assert "LLM_API_KEY" in steps[run_index]["env"]
    assert not any(step.get("uses", "").startswith("openai/codex-action") for step in steps)
    assert not agent["jobs"]["agent"].get("env", {}).get("OPENAI_API_KEY")
    finalizer = next(step for step in steps if "local_gateway.py stop" in step.get("run", ""))
    assert finalizer["if"].startswith("always()")
