"""CI agent evidence must reflect real MCP responses and fail closed on incomplete runs."""
from __future__ import annotations

import asyncio
import json
import sys
import tomllib
from pathlib import Path
from types import SimpleNamespace

import httpx
import pytest
from mcp.types import CallToolResult, TextContent

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import agent_ci
import demo_e2e
import demo_opencode
from agent_mcp_relay import forward


def test_action_mcp_config_is_valid_toml_and_has_no_credentials(tmp_path):
    config = agent_ci.codex_config(tmp_path, "http://127.0.0.1:12345")
    parsed = tomllib.loads("\n".join(f"{key} = {value}" for key, value in config.items()))
    assert parsed["features"]["shell_tool"] is False
    assert parsed["features"]["multi_agent"] is False
    assert parsed["mcp_servers"]["e2e"]["required"] is True
    assert parsed["mcp_servers"]["e2e"]["command"] == sys.executable
    assert "http://127.0.0.1:12345/mcp/" in parsed["mcp_servers"]["e2e"]["args"]
    assert not any("api_key" in key or "model_provider" in key for key in config)


@pytest.mark.parametrize("kind", ["success", "tool-error", "exception", "unstructured-error"])
async def test_relay_records_actual_response_and_failures(tmp_path, kind):
    class Upstream:
        async def call_tool(self, name, arguments):
            assert name == "file_read" and arguments == {"session_id": "owned", "path": "result.json"}
            if kind == "exception":
                raise ConnectionError("gateway disconnected")
            if kind == "unstructured-error":
                return CallToolResult(isError=True, content=[TextContent(type="text", text="bad request")])
            return CallToolResult(isError=kind == "tool-error", content=[],
                                  structuredContent={"content": "actual upstream result"})

    audit = tmp_path / "audit.jsonl"
    result = await forward(Upstream(), "file_read", {"session_id": "owned", "path": "result.json"}, audit)
    record = json.loads(audit.read_text())
    assert record["tool"] == "file_read" and record["arguments"]["session_id"] == "owned"
    assert record["started_at"] and record["finished_at"]
    if kind == "success":
        assert record["result"] == {"content": "actual upstream result"} and not result.isError
    else:
        assert "error" in record["result"] and result.isError


async def test_relay_blocks_tools_outside_allowlist(tmp_path):
    class Upstream:
        async def call_tool(self, *_):
            raise AssertionError("Disallowed tool reached gateway")

    audit = tmp_path / "audit.jsonl"
    result = await forward(Upstream(), "shell", {"command": "echo forbidden"}, audit)
    assert result.isError
    assert "not allowed" in json.loads(audit.read_text())["result"]["error"]


async def test_relay_records_interrupted_call_as_error(tmp_path):
    class Upstream:
        async def call_tool(self, *_):
            raise asyncio.CancelledError

    audit = tmp_path / "audit.jsonl"
    with pytest.raises(asyncio.CancelledError):
        await forward(Upstream(), "command_run", {}, audit)
    assert "interrupted" in json.loads(audit.read_text())["result"]["error"]


@pytest.mark.parametrize("outcome", ["success", "failure", "cancelled", "skipped", ""])
def test_finalizer_requires_successful_agent_and_checks_before_cleanup(tmp_path, monkeypatch, outcome):
    agent_ci.save_report(tmp_path, {"status": "RUNNING", "errors": [], "checks": []})
    (tmp_path / "state.json").write_text(json.dumps({"base_url": "http://localhost:1", "run_id": "owned"}))
    (tmp_path / "mcp-audit.jsonl").write_text('{"tool":"workspace_create"}\n')
    order = []
    client = SimpleNamespace(ping=lambda: None, close=lambda: order.append("close"))
    monkeypatch.setattr(agent_ci.docker, "from_env", lambda **_: client)

    def verify(*args):
        order.append("verify")
        args[-1].extend({"name": f"check-{n}", "passed": True} for n in range(12))

    monkeypatch.setattr(agent_ci, "verify", verify)
    monkeypatch.setattr(agent_ci, "stop_gateway", lambda _: order.append("stop"))
    monkeypatch.setattr(agent_ci, "cleanup", lambda *_: order.append("cleanup"))
    code = agent_ci.finalize(tmp_path, outcome)
    report = json.loads((tmp_path / "report.json").read_text())
    assert (code == 0) == (outcome == "success")
    assert report["status"] == ("PASS" if outcome == "success" else "FAIL")
    assert order == ["verify", "stop", "cleanup", "close"]


def test_finalizer_rejects_missing_evidence_without_docker(tmp_path):
    assert agent_ci.finalize(tmp_path, "success") == 1
    report = json.loads((tmp_path / "report.json").read_text())
    assert report["status"] == "FAIL" and report["total"] == 0


def test_gateway_cleanup_refuses_reused_pid(monkeypatch):
    monkeypatch.setattr(agent_ci, "process_identity", lambda _: "different-birth-time")
    monkeypatch.setattr(agent_ci.os, "killpg", lambda *_: pytest.fail("Signalled unrelated process"))
    with pytest.raises(RuntimeError, match="reused"):
        agent_ci.stop_gateway({"pid": 123, "process_identity": "original-birth-time"})


def test_verifier_keeps_checking_after_failed_command_with_empty_stdout(tmp_path, monkeypatch):
    row = {"session_id": "sid", "workspace_id": "wid", "state": "STANDBY", "sandbox_id": None}
    monkeypatch.setattr(demo_e2e, "sessions", lambda _: [row])
    calls = []

    def call(tool, result, **arguments):
        calls.append({"tool": tool, "result": result, "arguments": {"session_id": "sid", **arguments}})

    expected = {"run_id": "run", "total": 110, "count": 10}
    call("workspace_create", {})
    call("file_write", {}, path="app.py")
    call("file_write", {}, path="input.json")
    call("sandbox_start", {"sandbox_id": "sandbox"})
    call("command_run", {"exit_code": -1, "stdout": "", "error_detail": "invalid cwd"})
    call("command_run", {"exit_code": 0, "sandbox_id": "sandbox", "stdout": json.dumps({**expected, "total": 55})})
    call("sync_pull", {"applied": [{"path": "result.json"}]})
    call("file_read", {"content": json.dumps({**expected, "total": 55})}, path="result.json")
    call("file_edit", {}, path="app.py")
    call("command_run", {"exit_code": 0, "sandbox_id": "sandbox", "stdout": json.dumps(expected),
                         "sync": {"pushed": True, "put": 1}})
    call("sync_pull", {"applied": [{"path": "result.json"}]})
    call("file_read", {"content": json.dumps(expected)}, path="result.json")
    call("sandbox_stop", {})
    call("sandbox_status", {"state": "STANDBY"})
    call("file_read", {"content": json.dumps(expected)}, path="result.json")
    client = SimpleNamespace(containers=SimpleNamespace(list=lambda **_: []),
                             volumes=SimpleNamespace(list=lambda **_: []))
    monkeypatch.setattr(demo_e2e.httpx, "get", lambda *_, **__: httpx.Response(200, json=expected))
    checks = []
    demo_e2e.verify(calls, tmp_path, "http://test", "run", client, checks)
    assert len(checks) == 12
    assert not checks[1]["passed"] and not checks[4]["passed"] and not checks[5]["passed"]
    assert checks[-1]["passed"]


@pytest.mark.parametrize("endpoint,allowed", [(demo_opencode.BASE_URL, True), ("https://other.example/v1", False)])
def test_opencode_only_reuses_credential_for_matching_gateway(tmp_path, monkeypatch, endpoint, allowed):
    monkeypatch.delenv("VIETTEL_API_KEY", raising=False)
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path))
    config = tmp_path / "opencode/opencode.json"
    config.parent.mkdir()
    config.write_text(json.dumps({"providers": {"viettel": {"settings": {
        "baseURL": endpoint, "apiKey": "test-credential"}}}}))
    if allowed:
        assert demo_opencode.credential()[0] == "test-credential"
    else:
        with pytest.raises(RuntimeError, match="Missing Viettel"):
            demo_opencode.credential()


def test_opencode_redacts_key_from_captured_logs(tmp_path):
    for name in ["agent-events.jsonl", "agent-stderr.log"]:
        (tmp_path / name).write_text('diagnostic with test-credential')
    demo_opencode.redact_logs(tmp_path, "test-credential")
    assert all("test-credential" not in p.read_text() for p in tmp_path.iterdir())
