"""Protocol decoding and fail-closed gates; real Docker/MCP evidence is generated separately."""
from __future__ import annotations

import copy
import json
import sys
from pathlib import Path

import pytest
from mcp.types import CallToolResult, TextContent

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from ci_quality_gate import JOBS, evaluate
from mcp_regression import InfrastructureError, arguments_for, main, payload, select_cases


def test_protocol_selection_reuses_frozen_expected_values_without_agent_goals():
    cases, _ = select_cases([])
    assert len(cases) == 14 and all(c["required"] and c["expected_tool_calls"] for c in cases)
    assert not any(c.get("kind") in {"goal_acceptance", "auth_rejection"} for c in cases)
    for test_id in ["MCP_GOAL_002", "MCP_INT_003"]:
        with pytest.raises(InfrastructureError, match="scripted MCP cases"):
            select_cases([test_id])


def test_protocol_payload_keeps_native_validation_errors_and_structured_business_errors():
    result = CallToolResult(content=[TextContent(type="text", text="path: field required")], isError=True)
    assert payload(result) == {"error": {"message": "path: field required"}}
    result = CallToolResult(content=[], structuredContent={"error": {"code": "invalid_request"}})
    assert payload(result) == {"error": {"code": "invalid_request"}}
    # A plain-text success is not silently manufactured into a valid object.
    with pytest.raises(ValueError, match="no object payload"):
        payload(CallToolResult(content=[TextContent(type="text", text="PASS")]))


def test_input_matchers_become_concrete_fixtures_without_changing_the_oracle():
    cases, _ = select_cases(["MCP_ACC_001"])
    case = cases[0]
    before = copy.deepcopy(case)
    data = arguments_for(case, case["expected_tool_calls"][1])
    program = arguments_for(case, case["expected_tool_calls"][2])
    assert json.loads(data["content"])["numbers"] == list(range(1, 11))
    assert "sum(data[\"numbers\"]) * MULTIPLIER" in program["content"]
    assert "55" not in program["content"] and "110" not in program["content"]
    assert case == before


def test_protocol_missing_target_produces_error_evidence_without_requiring_an_llm(tmp_path, monkeypatch):
    for name in ["MCP_SERVER_URL", "LLM_API_KEY", "VIETTEL_API_KEY", "LLM_MODEL"]:
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv("MCP_ENVIRONMENT", "local")
    folder = tmp_path / "run"
    assert main(["--output-dir", str(folder)]) == 2
    report = json.loads((folder / "report.json").read_text())
    assert report["status"] == "ERROR" and report["driver"] == "mcp-python"
    assert report["counts"]["passed"] == 0 and len(report["selected_case_ids"]) == 14
    assert not list(folder.glob("*/events.jsonl"))


@pytest.mark.parametrize("ref,event,agent_required", [
    ("refs/heads/main", "push", True),
    ("refs/heads/main", "workflow_dispatch", True),
    ("refs/pull/1/merge", "pull_request", False),
    ("refs/heads/codex/work", "push", False),
])
def test_system_gate_requires_selected_jobs_and_only_allows_intended_agent_skips(ref, event, agent_required):
    needs = {j: {"result": "success" if agent_required or j not in {"agent", "spec"} else "skipped"} for j in JOBS}
    assert evaluate(needs, ref, event)["status"] == "PASS"
    for job in JOBS:
        for wrong in ["failure", "cancelled", "missing", "skipped" if needs[job]["result"] == "success" else "success"]:
            changed = copy.deepcopy(needs)
            changed[job]["result"] = wrong
            assert evaluate(changed, ref, event)["status"] == "FAIL", (job, wrong)
        missing = copy.deepcopy(needs)
        del missing[job]
        assert evaluate(missing, ref, event)["status"] == "FAIL"
    assert evaluate({**needs, "unexpected": {"result": "success"}}, ref, event)["status"] == "FAIL"


def test_protocol_job_has_no_llm_secrets_and_always_cleans_up():
    import yaml
    root = Path(__file__).resolve().parents[1]
    workflow = yaml.safe_load((root / ".github/workflows/test.yml").read_text())
    job = workflow["jobs"]["mcp_regression"]
    assert job["needs"] == "integration" and "secrets" not in job
    assert "LLM_" not in json.dumps(job) and "opencode/cli" not in json.dumps(job)
    assert any(s.get("if") == "always()" and "local_gateway.py stop" in s.get("run", "") for s in job["steps"])
    gate = workflow["jobs"]["quality_gate"]
    assert gate["if"] == "always()" and set(gate["needs"]) == JOBS
    assert "continue-on-error" not in json.dumps(workflow)
