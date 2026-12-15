"""Quality gates for native OpenCode evidence, scenario contracts, budgets and secret handling."""
from __future__ import annotations

import copy
import json
import sys
from pathlib import Path
from xml.etree import ElementTree

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "mcp-testing/scripts"))
import run_tests
from generate_report import Redactor, write_reports
from run_tests import (
    InfrastructureError,
    annotation_message,
    auth_rejected,
    command,
    config_for,
    load_cases,
    main,
    quality_gate,
    target,
)
from validate_results import EvidenceError, matches, parse_events, validate, validate_tool_calls


def event(tool, args, output, call_id="one", status="completed"):
    return {"type": "tool_use", "part": {"id": call_id, "tool": tool,
        "state": {"status": status, "input": args, "output": json.dumps(output)}}}


def fixture():
    case = next(c for c in load_cases("all", [])[0] if c["id"] == "MCP_INT_001")
    sid = "a" * 32
    rows = [{"type": "step_start"},
        event("sandbox_workspace_create", {"name": "mcp-MCP_INT_001-run"}, {"session_id": sid, "workspace_id": "wid"}),
        event("sandbox_sandbox_status", {"session_id": sid}, {"state": "STANDBY"}, "two"),
        {"type": "text", "part": {"text": json.dumps({"test_id": case["id"], "observations": [], "errors": [], "PASS": True})}},
        {"type": "step_finish", "part": {"reason": "stop"}}]
    return case, rows


def evidence(rows):
    return parse_events("\n".join(json.dumps(row) for row in rows))


def test_actual_tool_evidence_and_dynamic_id_binding_pass():
    case, rows = fixture()
    assertions = validate(case, evidence(rows), {"run_id": "run", "test_id": case["id"]})
    assert all(item["passed"] for item in assertions)


def test_fixed_tasks_have_terminal_boundary_without_response_oracles():
    cases = load_cases("all", [])[0] + load_cases("all", [], run_tests.MODULE / "spec/frozen")[0]
    for case in cases:
        task = run_tests.render_task(case, {"run_id": "probe", "test_id": case["id"]})
        steps = case["expected_tool_calls"]
        if case.get("kind") == "goal_acceptance" or not steps:
            assert "Execution boundary:" not in task
            continue
        assert f"Execution boundary: exactly {len(steps)} listed MCP tool calls" in task
        assert f"Step {len(steps)} ({steps[-1]['name']}) is the terminal tool call." in task
        assert "STOP tool use" in task and "Reporting is text, not a tool call" in task
        assert "expected_output" not in task and "output_schema" not in task


def test_auto009_ci_extra_command_still_fails_without_weakening_oracle():
    recorded = json.loads((Path(__file__).parent / "fixtures/mcp-auto009-extra-call.json").read_text())
    case = load_cases("all", ["MCP_AUTO_009"])[0][0]
    calls = recorded["calls"]
    assert len(calls) == 20 and len(case["expected_tool_calls"]) == 19
    assert calls[-1]["arguments"]["command"] == "true"
    failed = [item for item in validate_tool_calls(case, calls, recorded["bindings"]) if not item["passed"]]
    assert [item["name"] for item in failed] == ["exact tool order and count"]
    assert failed[0]["error_category"] == "agent"
    # Offline control only: the original required 19 calls were valid. The CI trace stays FAIL.
    assert all(item["passed"] for item in validate_tool_calls(case, calls[:19], recorded["bindings"]))
    task = run_tests.render_task(case, {"run_id": "probe", "test_id": case["id"]})
    for number in range(1, 20):
        assert f"\n{number}. " in task
    assert "19. sandbox_status B" in task and "LỜI GỌI TOOL CUỐI CÙNG" in task


def test_wrong_tool_is_not_misreported_as_a_broken_mcp_output():
    case, rows = fixture()
    rows[2] = event("sandbox_file_read", {"session_id": "a" * 32, "path": "file.txt"},
                    {"content": "valid file result"}, "two")
    failed = [a for a in validate(case, evidence(rows), {"run_id": "run", "test_id": case["id"]}) if not a["passed"]]
    assert failed and all(a["error_category"] == "agent" for a in failed)
    assert any(a["name"].endswith("tool identity") for a in failed)


def test_scenario_prompt_cannot_use_an_id_captured_only_after_execution(tmp_path, monkeypatch):
    original = run_tests.MODULE / "scenarios"
    target = tmp_path / "scenarios"
    target.mkdir()
    for file in original.glob("*.json"):
        data = json.loads(file.read_text())
        if file.name == "automation.json":
            data[0]["prompt"] += " {{sid}}"
        (target / file.name).write_text(json.dumps(data))
    monkeypatch.setattr(run_tests, "MODULE", tmp_path)
    with pytest.raises(InfrastructureError, match="Unbound scenario variable: sid"):
        load_cases("all", [])


@pytest.mark.parametrize("mutation", ["missing", "extra", "order", "wrong-argument", "missing-argument", "extra-argument", "wrong-output", "no-tools"])
def test_model_pass_claim_cannot_override_bad_tool_evidence(mutation):
    case, rows = fixture()
    if mutation == "missing": del rows[2]
    elif mutation == "extra": rows.insert(2, event("sandbox_file_delete", {}, {}, "unexpected"))
    elif mutation == "order": rows[1], rows[2] = rows[2], rows[1]
    elif mutation == "wrong-argument": rows[2]["part"]["state"]["input"]["session_id"] = "invented"
    elif mutation == "missing-argument": rows[2]["part"]["state"]["input"] = {}
    elif mutation == "extra-argument": rows[1]["part"]["state"]["input"]["conflict_policy"] = "invalid-policy"
    elif mutation == "wrong-output": rows[2]["part"]["state"]["output"] = '{"state":"RUNNING"}'
    elif mutation == "no-tools": rows = [row for row in rows if row["type"] != "tool_use"]
    assert not all(item["passed"] for item in validate(case, evidence(rows), {"run_id": "run", "test_id": case["id"]}))


def test_single_fenced_json_is_parsed_but_not_arbitrary_prose():
    _, rows = fixture()
    original = rows[-2]["part"]["text"]
    rows[-2]["part"]["text"] = "Observed execution.\n```json\n" + original + "\n```"
    assert evidence(rows)["agent_output"]["test_id"] == "MCP_INT_001"
    rows[-2]["part"]["text"] = "Everything PASS, trust me"
    assert evidence(rows)["agent_output"] is None
    rows[-2]["part"]["text"] = "Observed result:\n" + original
    assert evidence(rows)["agent_output"]["test_id"] == "MCP_INT_001"
    rows[-2]["part"]["text"] = original + "\n" + original
    assert evidence(rows)["agent_output"] is None


def test_incomplete_conflicting_and_malformed_events_fail_closed():
    _, rows = fixture()
    duplicate = copy.deepcopy(rows[1]);duplicate["part"]["state"]["input"] = {"name": "changed"}
    with pytest.raises(EvidenceError, match="Conflicting"):
        evidence([*rows, duplicate])
    rows[1]["part"]["state"]["status"] = "running"
    with pytest.raises(EvidenceError, match="Incomplete"):
        evidence(rows)
    with pytest.raises(EvidenceError, match="Malformed"):
        parse_events('{broken')


def test_identical_duplicate_events_are_not_counted_as_extra_calls():
    _, rows = fixture()
    assert len(evidence([*rows, rows[1]])["calls"]) == 2


def test_expected_mcp_error_is_checked_by_code():
    case = next(c for c in load_cases("all", [])[0] if c["id"] == "MCP_INT_002")
    _, rows = fixture()
    rows[1:3] = [event("sandbox_sandbox_status", {"session_id": "missing-run"}, {"error": {"code": "session_not_found"}})]
    rows[-2]["part"]["text"] = json.dumps({"test_id": case["id"], "observations": [], "errors": []})
    assert all(item["passed"] for item in validate(case, evidence(rows), {"run_id": "run"}))
    rows[1]["part"]["state"]["output"] = '{"error":{"code":"internal_error"}}'
    assert not all(item["passed"] for item in validate(case, evidence(rows), {"run_id": "run"}))


def test_json_numbers_booleans_and_run_ids_are_not_interchangeable():
    assert not matches(True, 1)
    assert not matches('not json', {"$json": {"total": 55}})
    assert not matches('{"total":55,"run_id":"other"}', {"$json": {"total": 55, "run_id": "own"}})


@pytest.mark.parametrize("actual", [
    "2026-12-10T11:02:00+07:00", "2026-12-10T04:02:00Z",
])
def test_renew_matcher_compares_the_observed_timestamp_instant(actual):
    expected = {"$datetime_delta": {"from": "2026-12-10T04:00:00+00:00", "seconds": 120}}
    assert matches(actual, expected)


@pytest.mark.parametrize("actual,spec", [
    ("2026-12-10T04:00:00Z", {"from": "2026-12-10T04:00:00Z", "seconds": 120}),
    ("2026-12-10T04:01:59Z", {"from": "2026-12-10T04:00:00Z", "seconds": 120}),
    ("2026-12-10T04:02:00", {"from": "2026-12-10T04:00:00Z", "seconds": 120}),
    ("not-a-timestamp", {"from": "2026-12-10T04:00:00Z", "seconds": 120}),
    (None, {"from": "2026-12-10T04:00:00Z", "seconds": 120}),
    ("2026-12-10T04:02:00Z", {"from": "invalid", "seconds": 120}),
    ("2026-12-10T04:02:00Z", {"from": "2026-12-10T04:00:00Z", "seconds": True}),
    ("2026-12-10T04:02:00Z", {"from": "2026-12-10T04:00:00Z", "seconds": -120}),
])
def test_renew_matcher_rejects_unchanged_wrong_or_untrusted_expiry(actual, spec):
    assert not matches(actual, {"$datetime_delta": spec})


def test_renew_gate_uses_expiry_from_tool_evidence_not_model_claim():
    case = {"id": "MCP_AUTO_005", "expected_tool_calls": [
        {"name": "sandbox_status", "arguments": {"session_id": "own"},
         "capture": {"before": "expires_at"}},
        {"name": "sandbox_renew", "arguments": {"session_id": "own", "ttl_seconds": 120},
         "expected_output": {"expires_at": {"$datetime_delta": {"from": "{{before}}", "seconds": 120}}}},
    ]}
    rows = [event("sandbox_sandbox_status", {"session_id": "own"},
                  {"expires_at": "2026-12-10T04:00:00Z"}),
            event("sandbox_sandbox_renew", {"session_id": "own", "ttl_seconds": 120},
                  {"expires_at": "2026-12-10T04:02:00Z"}, "two"),
            {"type": "text", "part": {"text": json.dumps({"test_id": case["id"], "observations": [], "errors": []})}},
            {"type": "step_finish", "part": {"reason": "stop"}}]
    assert all(a["passed"] for a in validate(case, evidence(rows), {}))
    rows[1]["part"]["state"]["output"] = '{"expires_at":"2026-12-10T04:00:00Z"}'
    assert any(not a["passed"] for a in validate(case, evidence(rows), {}))


@pytest.mark.parametrize("changes", [{"MCP_ENVIRONMENT": "production"},
    {"MCP_SERVER_URL": "https://prod.example/mcp", "MCP_ALLOWED_HOSTS": "prod.example"},
    {"MCP_SERVER_URL": "https://unapproved.example/mcp"},
    {"MCP_SERVER_URL": "http://user:secret@127.0.0.1/mcp"},
    {"MCP_HEALTH_URL": "https://other.example/health"}])
def test_production_unapproved_and_credential_urls_are_rejected(changes):
    env = {"MCP_ENVIRONMENT": "ci", "MCP_SERVER_URL": "http://127.0.0.1:9999/mcp/", **changes}
    with pytest.raises(InfrastructureError): target(env)


def test_allowlist_is_derived_from_scenario_without_copying_tool_definitions():
    case, _ = fixture()
    config = config_for(case, {}, {})
    agent = config["agents"]["mcp-tester"]
    allowed = {rule["action"] for rule in agent["permissions"] if rule["effect"] == "allow"}
    assert allowed == {"sandbox_workspace_create", "sandbox_sandbox_status"}
    assert agent["mode"] == "primary" and agent["steps"] == 8
    assert config["mcp"]["servers"]["sandbox"]["type"] == "remote"
    assert agent["permissions"][0] == {"action": "*", "resource": "*", "effect": "deny"}


def test_missing_configuration_returns_two_and_generates_error_reports(tmp_path, monkeypatch):
    monkeypatch.setenv("MCP_ENVIRONMENT", "ci")
    monkeypatch.setenv("MCP_SERVER_URL", "http://127.0.0.1:9999/mcp/")
    monkeypatch.delenv("LLM_API_KEY", raising=False)
    folder = tmp_path / "report"
    assert main(["--output-dir", str(folder)]) == 2
    report = json.loads((folder / "report.json").read_text())
    assert report["status"] == "ERROR" and report["counts"]["passed"] == 0
    assert (folder / "junit.xml").exists() and (folder / "summary.md").exists()
    blocked = tmp_path / "not-a-directory"
    blocked.write_text("file")
    assert main(["--output-dir", str(blocked / "reports")]) == 2

    def malformed(*_):
        raise TypeError("malformed scenario configuration")

    monkeypatch.setattr(run_tests, "load_cases", malformed)
    assert main(["--output-dir", str(tmp_path / "malformed")]) == 2


def test_report_redacts_credentials_and_preserves_junit_failure_skip_counts(tmp_path):
    report = {"status": "FAIL", "exit_code": 1, "cases": [
        {"id": "one", "category": "automation", "required": True, "status": "FAIL", "error": "Bearer sensitive-value", "tool_calls": [{"apiKey": "sensitive-value"}]},
        {"id": "two", "category": "integration", "required": False, "status": "SKIPPED"}]}
    write_reports(tmp_path, report, Redactor(["sensitive-value"]))
    assert all("sensitive-value" not in file.read_text() for file in tmp_path.iterdir())
    xml = ElementTree.parse(tmp_path / "junit.xml").getroot()
    assert xml.get("failures") == "1" and xml.get("skipped") == "1"
    raw = [{"name": "APIError", "data": {"statusCode": 401, "message": "invalid api key sensitive-value", "headers": {"Set-Cookie": "private-cookie"}}}]
    message = annotation_message({"infrastructure_error": "OpenCode/LLM provider error: " + json.dumps(raw)})
    assert "HTTP 401" in message and "authentication rejected" in message
    assert "sensitive-value" not in message and "private-cookie" not in message
    raw = [{"type": "provider.auth", "message": "Authentication Error: sensitive-value", "status": 401}]
    message = annotation_message({"infrastructure_error": "OpenCode/LLM provider error: " + json.dumps(raw)})
    assert "HTTP 401" in message and "authentication rejected" in message
    assert "sensitive-value" not in message


def test_failure_summary_contains_redacted_actual_values_without_counting_passed_assertions(tmp_path):
    report = {"status": "FAIL", "exit_code": 1, "cases": [
        {"id": "MCP_AUTO_002", "category": "automation", "required": True, "status": "FAIL",
         "error": "mismatch", "tool_calls": [], "assertions": [
             {"name": "order", "passed": False, "expected": ["sandbox_status"], "actual": ["sensitive-value"]},
             {"name": "good-output", "passed": True, "actual": "do-not-copy-this-assertion"}]}]}
    write_reports(tmp_path, report, Redactor(["sensitive-value"]))
    summary = (tmp_path / "summary.md").read_text()
    details = json.loads((tmp_path / "failure-details.json").read_text())
    assert details[0]["failed_assertions"][0]["actual"] == ["[REDACTED]"]
    assert '"expected"' in summary and '"actual"' in summary
    assert "sensitive-value" not in summary and "do-not-copy-this-assertion" not in summary
    assert json.loads((tmp_path / "report.json").read_text())["counts"]["failed"] == 1


def test_model_step_budget_interrupts_a_run_and_saves_events(tmp_path):
    code = "import json,time; print(json.dumps({'type':'step_start'}),flush=True); print(json.dumps({'type':'step_start'}),flush=True); time.sleep(20)"
    result = command([sys.executable, "-c", code], tmp_path, {}, tmp_path, Redactor(), 3, 1)
    assert result["interrupted"] == "model-step budget exceeded"
    assert (tmp_path / "events.jsonl").exists()


@pytest.mark.parametrize("cases,code", [([], 1),
    ([{"status": "PASS", "required": True}, {"status": "SKIPPED", "required": False}], 0),
    ([{"status": "FAIL", "required": True}], 1),
    ([{"status": "SKIPPED", "required": True}], 1),
    ([{"status": "ERROR", "required": True}], 2),
    ([{"status": "SKIPPED", "required": False}], 1),
    ([{"status": "PASS", "required": False}], 0)])
def test_quality_gate_exit_codes_cannot_hide_empty_missing_or_infrastructure_cases(cases, code):
    assert quality_gate(cases) == code


def test_llm_auth_failure_is_not_misclassified_as_mcp_auth_rejection():
    assert not auth_rejected({"calls": [], "provider_errors": [{"name": "APIError", "message": "MCP tool definitions in request; LLM API 401"}]}, "")
    assert not auth_rejected({"calls": [], "provider_errors": []}, "")
    assert auth_rejected({"calls": [], "provider_errors": [{"name": "McpConnectionError", "message": "401 Unauthorized"}]}, "")


def test_cleanup_only_stops_observed_owned_sessions_and_does_not_repeat_stop(tmp_path, monkeypatch):
    sid = "a" * 32
    calls = [{"tool": "sandbox_workspace_create", "arguments": {}, "result": {"session_id": sid}},
             {"tool": "sandbox_sandbox_start", "arguments": {"session_id": sid}, "result": {}},
             {"tool": "sandbox_sandbox_start", "arguments": {"session_id": "unowned"}, "result": {}}]
    invoked = []

    def cli(argv, *args):
        invoked.append(argv)
        row = event("sandbox_sandbox_stop", {"session_id": sid, "force": False}, {"state": "STANDBY"})
        return {"events": json.dumps(row), "interrupted": None, "exit_code": 0}

    monkeypatch.setattr(run_tests, "command", cli)
    case = {"id": "MCP_ACC_001", "cleanup": {"mode": "stop_owned_sandbox"}}
    results = run_tests.cleanup_owned(case, calls, "opencode", tmp_path, {}, tmp_path, Redactor())
    assert len(invoked) == 1 and results[0]["passed"]
    assert "unowned" not in invoked[0][-1]
    calls.append({"tool": "sandbox_sandbox_stop", "arguments": {"session_id": sid}, "result": {"state": "STANDBY"}})
    assert run_tests.cleanup_owned(case, calls, "opencode", tmp_path, {}, tmp_path, Redactor()) == []
    assert len(invoked) == 1
