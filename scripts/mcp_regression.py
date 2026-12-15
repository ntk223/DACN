"""Run fixed regression steps over the real MCP protocol using the installed MCP library.

No LLM, custom SDK, proxy, generated expected values, or simulated agent events.
The OpenCode module remains a separate execution path with its own agent evidence.
"""
from __future__ import annotations

import argparse
import asyncio
import hashlib
import json
import os
import re
import shutil
import sys
import time
import uuid
from datetime import UTC, datetime, timedelta
from pathlib import Path

import httpx
from mcp import ClientSession
from mcp.client.streamable_http import streamable_http_client

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "mcp-testing/scripts"))
from generate_report import Redactor, write_reports
from run_tests import InfrastructureError, load_cases, quality_gate, target
from validate_results import EvidenceError, field, matches, resolve, validate_tool_calls

WORKLOAD = ROOT / "tests/fixtures/mcp-regression/app.py"


def arguments_for(case, step):
    """Resolve input matchers into actual input fixtures, never into expected outputs."""
    args = dict(step["arguments"])
    for key, value in args.items():
        if not isinstance(value, dict):
            continue
        if key == "content" and set(value) == {"$json"}:
            args[key] = json.dumps(value["$json"], ensure_ascii=False)
        elif (case["id"], step["name"], args.get("path"), key) == ("MCP_ACC_001", "file_write", "app.py", "content"):
            args[key] = WORKLOAD.read_text()
        else:
            raise InfrastructureError("No concrete input fixture for " + case["id"] + ": " + key)
        if not matches(args[key], value):
            raise InfrastructureError("Concrete input fixture violates the declared input constraint")
    return args


def select_cases(only, pack=None):
    cases, manifest = load_cases("all", only, pack)
    eligible = [c for c in cases if c.get("expected_tool_calls") and c.get("kind") != "goal_acceptance"]
    if not eligible or set(only) - {c["id"] for c in eligible}:
        raise InfrastructureError("Choose scripted MCP cases; agent goals and native auth rejection stay in OpenCode")
    for case in eligible:
        bindings = {"run_id": "preflight", "test_id": case["id"]}
        for step in case["expected_tool_calls"]:
            arguments_for(case, resolve(step, bindings))
            bindings.update({k: "preflight" for k in step.get("capture", {})})
    return eligible, manifest


def payload(raw):
    """Decode actual structured/text responses, retaining native validation error text."""
    if isinstance(raw.structuredContent, dict):
        return raw.structuredContent
    text = "\n".join(b.text for b in raw.content if b.type == "text")
    try:
        value = json.loads(text)
        if isinstance(value, dict):
            return value
    except ValueError:
        pass
    if raw.isError and text:
        return {"error": {"message": text}}
    raise EvidenceError("MCP tool result has no object payload or native error text")


def assertion(name, passed, expected, actual, category="mcp"):
    return {"name": name, "passed": bool(passed), "expected": expected, "actual": actual,
            "error_category": None if passed else category}


async def execute(case, url, headers, folder, redactor, run_id):
    folder.mkdir()
    started = time.monotonic()
    result = {k: case[k] for k in ["id", "category", "required", "severity", "description"]}
    result.update(status="FAIL", driver="mcp-python", assertions=[], tool_calls=[], cleanup=[],
                  evidence=case["id"] + "/protocol.jsonl")
    bindings = {"run_id": run_id, "test_id": case["id"]}
    calls, owned, started_sessions, stopped = result["tool_calls"], set(), set(), set()
    trace = folder / "protocol.jsonl"
    trace.touch()

    def record(observation):
        calls.append(observation)
        with trace.open("a") as stream:
            stream.write(json.dumps(redactor.clean(observation), ensure_ascii=False) + "\n")

    try:
        async with (
            httpx.AsyncClient(headers=headers, timeout=httpx.Timeout(60, read=case["timeout_seconds"]),
                              follow_redirects=False) as http,
            streamable_http_client(url, http_client=http) as (read, write, _),
            ClientSession(read, write, read_timeout_seconds=timedelta(seconds=case["timeout_seconds"])) as client,
        ):
            try:
                async with asyncio.timeout(case["timeout_seconds"]):
                    await client.initialize()
                    discovered, cursor = set(), None
                    while True:
                        page = await client.list_tools(cursor=cursor)
                        discovered.update(t.name for t in page.tools)
                        cursor = page.nextCursor
                        if not cursor:
                            break
                    needed = {t["name"] for t in case["expected_tool_calls"]}
                    result["assertions"].append(assertion("MCP initialize and tool discovery", needed <= discovered,
                                                           sorted(needed), sorted(discovered)))
                    if needed <= discovered:
                        for template in case["expected_tool_calls"]:
                            step = resolve(template, bindings)
                            step["arguments"] = arguments_for(case, step)
                            call_started = time.monotonic()
                            raw = await client.call_tool(step["name"], step["arguments"])
                            value = payload(raw)
                            record({"tool": step["name"], "arguments": step["arguments"], "result": value,
                                    "status": "error" if raw.isError else "completed",
                                    "protocol_result": raw.model_dump(mode="json", by_alias=True),
                                    "duration_seconds": round(time.monotonic() - call_started, 3)})
                            sid = step["arguments"].get("session_id")
                            if step["name"] == "workspace_create":
                                returned = value.get("session_id")
                                if isinstance(returned, str) and re.fullmatch(r"[0-9a-f]{32}", returned):
                                    owned.add(returned)
                            if sid in owned and step["name"] == "sandbox_start" and value.get("state") == "RUNNING":
                                started_sessions.add(sid)
                            if sid in owned and step["name"] == "sandbox_stop" and value.get("state") == "STANDBY":
                                stopped.add(sid)
                            # Stop on an unexpected MCP outcome; never execute later
                            # side effects using an invalid prerequisite or invented ID.
                            checked = validate_tool_calls({"expected_tool_calls": case["expected_tool_calls"][:len(calls)]},
                                                          calls, {"run_id": run_id, "test_id": case["id"]}, tool_prefix="")
                            if any(not a["passed"] for a in checked):
                                result["assertions"].extend(dict(a, name="stop after failed prerequisite: " + a["name"],
                                                                error_category="runner" if a["error_category"] == "agent" else a["error_category"])
                                                            for a in checked if not a["passed"])
                                break
                            for name, path in template.get("capture", {}).items():
                                bindings[name] = field(value, path)
                    checks = validate_tool_calls(case, calls, {"run_id": run_id, "test_id": case["id"]}, tool_prefix="")
                    for item in checks:
                        if item["error_category"] == "agent":
                            item["error_category"] = "runner"
                    result["assertions"].extend(checks)
            finally:
                for sid in sorted(owned & started_sessions - stopped):
                    try:
                        raw = await asyncio.wait_for(client.call_tool("sandbox_stop", {"session_id": sid, "force": False}), 10)
                        value = payload(raw)
                        result["cleanup"].append({"session_id": sid, "passed": not raw.isError and value.get("state") == "STANDBY",
                                                  "protocol_result": raw.model_dump(mode="json", by_alias=True)})
                    except Exception as exc:  # noqa: BLE001 — preserve transport/task-group failures in evidence
                        result["cleanup"].append({"session_id": sid, "passed": False, "error": str(exc)})
    except EvidenceError as exc:
        result["assertions"].append(assertion("valid MCP response evidence", False, "complete native response", str(exc)))
    except Exception as exc:  # noqa: BLE001 — preserve transport/task-group failures in evidence
        result.update(status="ERROR", error_category="mcp_transport", error=f"{type(exc).__name__}: {exc}")
    if result["status"] != "ERROR":
        failed = [a for a in result["assertions"] if not a["passed"]]
        if failed:
            result.update(error="; ".join(a["name"] for a in failed), error_category=failed[0]["error_category"])
        else:
            result["status"] = "PASS"
    if any(not c["passed"] for c in result["cleanup"]):
        result.update(status="ERROR", error_category="cleanup", error="Owned sandbox cleanup failed; see deployment cleanup")
    result["duration_seconds"] = round(time.monotonic() - started, 3)
    result = redactor.clean(result)
    (folder / "result.json").write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n")
    return result


async def run(args, env, folder, report, redactor):
    cases, manifest = select_cases(args.case, args.scenario_pack)
    report.update(scenario_sha256=manifest, selected_case_ids=[c["id"] for c in cases])
    (folder / "selected-scenarios.json").write_text(json.dumps(cases, ensure_ascii=False, indent=2) + "\n")
    if args.scenario_pack:
        shutil.copytree(args.scenario_pack, folder / "scenario-pack")
    files = [Path(__file__), WORKLOAD, ROOT / "mcp-testing/scripts/validate_results.py", ROOT / "mcp-testing/scripts/run_tests.py"]
    report["source_sha256"] = {str(p.relative_to(ROOT)): hashlib.sha256(p.read_bytes()).hexdigest() for p in files}
    url, health = target(env)
    report["target"] = url
    headers = {"Authorization": "Bearer " + env["MCP_ACCESS_TOKEN"]} if env.get("MCP_ACCESS_TOKEN") else {}
    async with httpx.AsyncClient(headers=headers, timeout=5, follow_redirects=False) as http:
        response = await http.get(health)
        if response.status_code != 200 or response.json().get("status") != "ok":
            raise InfrastructureError("Private deployment health check failed")
    report["health"] = {"status": "ok", "url": health}
    for case in cases:
        print("RUN " + case["id"], flush=True)
        result = await execute(case, url, headers, folder / case["id"], redactor, report["run_id"])
        report["cases"].append(result)
        print(result["status"] + " " + case["id"], flush=True)
        write_reports(folder, report, redactor)
    _, after = select_cases(args.case, args.scenario_pack)
    if after != manifest or any(hashlib.sha256(p.read_bytes()).hexdigest() != report["source_sha256"][str(p.relative_to(ROOT))] for p in files):
        raise InfrastructureError("Scenario or runner/oracle changed during execution")
    report["exit_code"] = quality_gate(report["cases"])
    report["status"] = {0: "PASS", 1: "FAIL", 2: "ERROR"}[report["exit_code"]]


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--case", action="append", default=[])
    parser.add_argument("--scenario-pack", type=Path)
    parser.add_argument("--output-dir", required=True, type=Path)
    args = parser.parse_args(argv)
    folder = args.output_dir.resolve()
    if folder.exists():
        parser.error("Use a fresh output directory")
    folder.mkdir(parents=True)
    env = dict(os.environ)
    redactor = Redactor([env.get("MCP_ACCESS_TOKEN"), env.get("LLM_API_KEY"), env.get("VIETTEL_API_KEY")])
    report = {"run_id": datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ-") + uuid.uuid4().hex[:8],
              "driver": "mcp-python", "status": "ERROR", "exit_code": 2, "cases": [],
              "scope": "Fixed MCP protocol regression; no agent or LLM; auth/goal coverage remains separate"}
    started = time.monotonic()
    try:
        asyncio.run(run(args, env, folder, report, redactor))
    except Exception as exc:  # noqa: BLE001 — preserve transport/task-group failures in evidence
        report.update(status="ERROR", exit_code=2, infrastructure_error=f"{type(exc).__name__}: {exc}")
    finally:
        report["duration_seconds"] = round(time.monotonic() - started, 3)
        write_reports(folder, report, redactor)
    print(f"{report['status']} (exit {report['exit_code']}): {folder / 'summary.md'}")
    return report["exit_code"]


if __name__ == "__main__":
    raise SystemExit(main())
