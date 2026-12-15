"""Standalone OpenCode MCP testing. Exit 0=required PASS, 1=test failure, 2=configuration/infrastructure."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import selectors
import shutil
import signal
import subprocess
import sys
import tempfile
import time
import uuid
from datetime import UTC, datetime
from pathlib import Path
from urllib.parse import urlsplit, urlunsplit

import httpx
from generate_report import Redactor, write_reports
from validate_results import EvidenceError, parse_events, resolve, validate

MODULE = Path(__file__).resolve().parents[1]
ROOT = MODULE.parent
VERSION = "2.4.5"


class InfrastructureError(RuntimeError):
    """An external prerequisite is unavailable, not a product/agent assertion failure."""


def target(env: dict) -> tuple[str, str]:
    url = env.get("MCP_SERVER_URL", "")
    parsed = urlsplit(url)
    allowed = set(env.get("MCP_ALLOWED_HOSTS", "127.0.0.1,localhost,::1").split(","))
    if env.get("MCP_ENVIRONMENT") not in {"local", "ci", "staging"}:
        raise InfrastructureError("MCP_ENVIRONMENT must explicitly be local, ci or staging; production is forbidden")
    if parsed.scheme not in {"http", "https"} or parsed.hostname not in allowed or parsed.username or parsed.password or parsed.query or parsed.fragment:
        raise InfrastructureError("MCP target is not an explicitly allowed non-production URL")
    if parsed.scheme != "https" and parsed.hostname not in {"127.0.0.1", "localhost", "::1"}:
        raise InfrastructureError("Remote MCP targets must use HTTPS")
    if any(piece in {"prod", "production"} for piece in re.split(r"[./_-]", parsed.hostname or "")):
        raise InfrastructureError("Production hostname is forbidden")
    health = env.get("MCP_HEALTH_URL") or urlunsplit((parsed.scheme, parsed.netloc, parsed.path.rstrip("/").rsplit("/", 1)[0] + "/health", "", ""))
    if urlsplit(health)[:2] != parsed[:2] or urlsplit(health).query or urlsplit(health).fragment:
        raise InfrastructureError("Health endpoint must use the same origin and no URL credentials/query")
    return url, health


def load_cases(suite: str, only: list[str], scenario_pack: Path | None = None) -> tuple[list[dict], dict]:
    base = MODULE / "scenarios"
    frozen = None
    if scenario_pack is not None:
        from spec_suite import verify_pack
        base = scenario_pack.resolve()
        frozen = verify_pack(base)
    files = [base / (name + ".json") for name in ["integration", "automation", "acceptance"]]
    if scenario_pack is None:
        files.append(base / "goals.json")
    cases, manifest = [], {}
    if frozen is not None:
        manifest["frozen_manifest"] = hashlib.sha256((base / "manifest.json").read_bytes()).hexdigest()
    for file in files:
        manifest[str(file.relative_to(MODULE)) if scenario_pack is None else file.name] = hashlib.sha256(file.read_bytes()).hexdigest()
        data = json.loads(file.read_text())
        if not isinstance(data, list):
            raise InfrastructureError("Scenario files must contain arrays")
        cases.extend(data)
    seen = set()
    for case in cases:
        if not isinstance(case, dict):
            raise InfrastructureError("Each scenario must be an object")
        for name in ["id", "description", "category", "prompt", "expected_tool_calls", "timeout_seconds", "severity", "required", "setup", "cleanup"]:
            if name not in case:
                raise InfrastructureError(f"Missing scenario field: {name}")
        if not isinstance(case["id"], str) or case["id"] in seen or not re.fullmatch(r"MCP_[A-Z]+_\d+", case["id"]):
            raise InfrastructureError("Duplicate or unsafe scenario ID")
        seen.add(case["id"])
        if case["category"] not in {"integration", "automation", "acceptance"} or not isinstance(case["required"], bool):
            raise InfrastructureError("Invalid scenario category/required value")
        if case.get("kind") == "goal_acceptance":
            from validate_goals import check_definition
            check_definition(case)
        if not isinstance(case["expected_tool_calls"], list) or (not case["expected_tool_calls"] and case.get("kind") not in {"auth_rejection", "goal_acceptance"}):
            raise InfrastructureError("An agent case must expect at least one actual MCP tool call")
        if type(case["timeout_seconds"]) is not int or type(case.get("max_llm_steps", 8)) is not int or not 1 <= case["timeout_seconds"] <= 600 or not 1 <= case.get("max_llm_steps", 8) <= 30:
            raise InfrastructureError("Invalid scenario timeout/model-step budget")
        if case["severity"] not in {"critical", "high", "medium", "low"}:
            raise InfrastructureError("Invalid scenario severity")
        bindings = {"run_id": "test", "test_id": case["id"]}
        try:
            if not isinstance(case["prompt"], str):
                raise EvidenceError("Scenario prompt must be a string")
            # Only these IDs exist before execution; captured session IDs belong
            # in expected observations, never unresolved task attachments.
            resolve(case["prompt"], bindings)
        except EvidenceError as exc:
            raise InfrastructureError(str(exc)) from exc
        for call in case["expected_tool_calls"]:
            if not isinstance(call, dict) or not isinstance(call.get("name"), str) or not re.fullmatch(r"[a-z][a-z0-9_]+", call["name"]):
                raise InfrastructureError("Unsafe allowlist tool name")
            if not isinstance(call.get("arguments"), dict):
                raise InfrastructureError("Expected tool arguments must be an object")
            try:
                resolve(call, bindings)
            except EvidenceError as exc:
                raise InfrastructureError(str(exc)) from exc
            bindings.update({name: "test" for name in call.get("capture", {})})
    selected = [case for case in cases if (suite == "all" or case["category"] == suite) and (not only or case["id"] in only)]
    if not selected or set(only) - {case["id"] for case in selected}:
        raise InfrastructureError("Empty selection or unknown scenario ID")
    return selected, manifest


def command(argv: list[str], cwd: Path, env: dict, folder: Path, redactor: Redactor,
            timeout: int, max_steps: int = 0) -> dict:
    """Stream CLI events with a hard wall-clock/log budget; never replay a command."""
    process = subprocess.Popen(argv, cwd=cwd, env=env, stdin=subprocess.DEVNULL,
                               stdout=subprocess.PIPE, stderr=subprocess.PIPE, start_new_session=True)
    selector = selectors.DefaultSelector()
    selector.register(process.stdout, selectors.EVENT_READ, "events")
    selector.register(process.stderr, selectors.EVENT_READ, "stderr")
    chunks = {"events": bytearray(), "stderr": bytearray()}
    step_buffer, steps = b"", 0
    reason = None
    deadline = time.monotonic() + timeout
    try:
        while selector.get_map():
            if time.monotonic() > deadline:
                reason = "timeout"
                break
            for key, _ in selector.select(timeout=0.1):
                data = os.read(key.fileobj.fileno(), 65536)
                if not data:
                    selector.unregister(key.fileobj)
                    continue
                chunks[key.data].extend(data)
                if sum(map(len, chunks.values())) > 16 * 1024 * 1024:
                    reason = "log budget exceeded"
                    break
                if key.data == "events" and max_steps:
                    step_buffer += data
                    while b"\n" in step_buffer:
                        line, step_buffer = step_buffer.split(b"\n", 1)
                        try:
                            steps += json.loads(line).get("type") == "step_start"
                        except (ValueError, AttributeError):
                            continue
                    if steps > max_steps:
                        reason = "model-step budget exceeded"
                        break
            if reason:
                break
    finally:
        selector.close()
        if process.poll() is None and not reason:
            try:
                process.wait(timeout=max(0.1, min(5, deadline - time.monotonic())))
            except subprocess.TimeoutExpired:
                reason = "process did not exit after closing output"
        if process.poll() is None:
            os.killpg(process.pid, signal.SIGTERM)
            try:
                process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                os.killpg(process.pid, signal.SIGKILL)
                process.wait(timeout=5)
        else:
            process.wait()
        process.stdout.close()
        process.stderr.close()
    result = {name: redactor.text(data.decode("utf-8", errors="replace")) for name, data in chunks.items()}
    for name, content in result.items():
        (folder / ("events.jsonl" if name == "events" else "stderr.log")).write_text(content)
    result.update(exit_code=process.returncode, interrupted=reason, model_steps=steps)
    return result


def config_for(case: dict, bindings: dict, env: dict) -> dict:
    config = json.loads((MODULE / "opencode.json").read_text())
    policy = [{"action": "*", "resource": "*", "effect": "deny"}]
    names = case["allowed_tools"] if case.get("kind") == "goal_acceptance" else {call["name"] for call in case["expected_tool_calls"]}
    policy.extend({"action": "sandbox_" + name, "resource": "*", "effect": "allow"} for name in sorted(names))
    config["permissions"] = policy
    agent = config["agents"]["mcp-tester"]
    agent["permissions"] = policy
    agent["steps"] = min(case.get("max_llm_steps", 8), int(env.get("MAX_LLM_STEPS", "20")))
    prompt_file = "goal-tester.md" if case.get("kind") == "goal_acceptance" else "mcp-tester.md"
    agent["system"] = (MODULE / "agents" / prompt_file).read_text()
    if env.get("MCP_ACCESS_TOKEN"):
        config["mcp"]["servers"]["sandbox"]["headers"] = {"Authorization": "Bearer {env:MCP_ACCESS_TOKEN}"}
    return config


def cleanup_owned(case: dict, calls: list[dict], executable: str, runtime: Path,
                  env: dict, folder: Path, redactor: Redactor) -> list[dict]:
    """One compensating stop per observed owned session; never retry the business scenario."""
    if case.get("cleanup", {}).get("mode") != "stop_owned_sandbox":
        return []
    owned = {call["result"].get("session_id") for call in calls if call["tool"] == "sandbox_workspace_create"}
    stopped = {call["arguments"].get("session_id") for call in calls if
               call["tool"] == "sandbox_sandbox_stop" and call["result"].get("state") == "STANDBY"}
    started = {call["arguments"].get("session_id") for call in calls if call["tool"] == "sandbox_sandbox_start"}
    results = []
    for sid in sorted(owned - stopped, key=str):
        if sid not in started or not isinstance(sid, str) or not re.fullmatch(r"[0-9a-f]{32}", sid):
            continue
        work = runtime / (case["id"] + "-cleanup-" + sid)
        work.mkdir()
        dest = folder / ("cleanup-" + sid)
        dest.mkdir()
        cleanup_case = {"expected_tool_calls": [{"name": "sandbox_stop"}], "max_llm_steps": 4}
        (work / "opencode.json").write_text(json.dumps(config_for(cleanup_case, {}, env)))
        prompt = (f"Test ID {case['id']}. Cleanup only: call sandbox_stop exactly once for session_id={sid}, "
                  "force=false. This ID was observed from workspace_create in this test. "
                  "Do not retry or call any other tool. Report the actual result as JSON.")
        actual = command([executable, "run", "--standalone", "--archived", "--agent", "mcp-tester",
                          "--format", "json", "--model", "gateway/target", prompt],
                         work, env, dest, redactor, 30, 4)
        try:
            evidence = parse_events(actual["events"])
            cleanup_calls = evidence["calls"]
            passed = not actual["interrupted"] and actual["exit_code"] == 0 and len(cleanup_calls) == 1 and all(
                call["tool"] == "sandbox_sandbox_stop" and call["arguments"].get("session_id") == sid and
                not call["arguments"].get("force") and call["result"].get("state") == "STANDBY"
                and "error" not in call["result"] for call in cleanup_calls)
            results.append({"session_id": sid, "passed": passed, "calls": cleanup_calls})
        except EvidenceError as exc:
            results.append({"session_id": sid, "passed": False, "error": str(exc)})
    return results


def auth_rejected(evidence: dict, stderr: str) -> bool:
    if evidence["calls"]:
        return False
    for error in evidence["provider_errors"]:
        name = str(error.get("name", "")) if isinstance(error, dict) else ""
        # An LLM API 401 is not evidence that the MCP target rejected its token.
        if "mcp" not in name.lower():
            return False
        if re.search(r"(?i)401|403|unauthori[sz]ed", json.dumps(error)):
            return True
    return bool(re.search(r"(?im)^.*(?:MCP (?:server|connection)|Mcp(?:Connection|Transport|Authentication)Error)[^\n]*(?:401|403|unauthori[sz]ed)", stderr))


def render_task(case: dict, bindings: dict) -> str:
    """Deliver command inputs verbatim; never attach response oracles or a goal's plan."""
    task = f"Test ID: {case['id']}\n{resolve(case['prompt'], bindings)}\n"
    commands = []
    if case.get("kind") != "goal_acceptance":
        for index, step in enumerate(case["expected_tool_calls"], 1):
            if step["name"] != "command_run":
                continue
            command_input = resolve(step["arguments"]["command"], bindings)
            if not isinstance(command_input, str):
                raise InfrastructureError("Command input must be literal text")
            fence = "`" * max(3, 1 + max((len(s) for s in re.findall(r"`+", command_input)), default=0))
            commands.extend([f"Step {index}: command_run.command, verbatim:", fence + "bash", command_input, fence])
    if commands:
        task += ("\nVerbatim command inputs for the existing numbered steps (no extra tool calls).\n"
                 "Copy the raw text inside each block into command_run.command exactly. The blocks are already\n"
                 "decoded text, not JSON string literals: do not add backslashes, quotes or shell escaping.\n"
                 "Do not include the code fences. Keep the original order, session IDs and timeouts.\n" + "\n".join(commands) + "\n")
    steps = case["expected_tool_calls"]
    if case.get("kind") != "goal_acceptance" and steps:
        task += (f"\nExecution boundary: exactly {len(steps)} listed MCP tool calls, one call per step.\n"
                 f"Step {len(steps)} ({steps[-1]['name']}) is the terminal tool call.\n"
                 "After its result, STOP tool use and return only the requested JSON object.\n"
                 "Reporting is text, not a tool call. Do not run an extra command (including true),\n"
                 "probe, restart, retry or self-check after the terminal step.\n")
    return task


def run_case(case: dict, executable: str, runtime: Path, env: dict, folder: Path, redactor: Redactor, run_id: str) -> dict:
    started = time.monotonic()
    result = {"id": case["id"], "category": case["category"], "required": case["required"],
              "severity": case["severity"], "description": case["description"], "status": "FAIL",
              "assertions": [], "tool_calls": [], "evidence": case["id"] + "/events.jsonl"}
    enabled = case.get("enabled_env")
    if enabled and env.get(enabled, "false").lower() == "true" and case.get("required_when_enabled"):
        result["required"] = True
    if enabled and env.get(enabled, "false").lower() != "true":
        if case["required"]:
            raise InfrastructureError(f"Required case {case['id']} needs {enabled}=true")
        result.update(status="SKIPPED", error=f"Optional coverage requires {enabled}=true", duration_seconds=0)
        return result
    work = runtime / case["id"]
    work.mkdir()
    folder.mkdir()
    bindings = {"run_id": run_id, "test_id": case["id"]}
    config = config_for(case, bindings, env)
    (work / "opencode.json").write_text(json.dumps(config, indent=2))
    task = render_task(case, bindings)
    # Only the task is attached. Expected assertions remain outside the agent's work directory.
    (work / "scenario.txt").write_text(task)
    (folder / "task.txt").write_text(redactor.text(task))
    budget = min(case.get("max_llm_steps", 8), int(env.get("MAX_LLM_STEPS", "20")))
    timeout = min(case["timeout_seconds"], int(env.get("TEST_TIMEOUT_SECONDS", "120")))
    child_env = dict(env)
    if case.get("kind") == "auth_rejection":
        child_env.pop("MCP_ACCESS_TOKEN", None)
        config["mcp"]["servers"]["sandbox"].pop("headers", None)
        (work / "opencode.json").write_text(json.dumps(config, indent=2))
    for kind in ["DATA", "STATE", "CONFIG", "CACHE"]:
        child_env[f"XDG_{kind}_HOME"] = str(runtime / "state" / case["id"] / kind.lower())
    actual = command([executable, "run", "--standalone", "--archived", "--agent", "mcp-tester",
                      "--format", "json", "--model", "gateway/target", "--file", str(work / "scenario.txt"),
                      "Execute the attached MCP scenario. Return the required JSON object."],
                     work, child_env, folder, redactor, timeout, budget)
    try:
        evidence = parse_events(actual["events"])
        result["tool_calls"] = evidence["calls"]
        result["agent_output"] = evidence["agent_output"]
        result["model_steps"] = evidence["steps"]
        if case.get("kind") == "auth_rejection":
            # Only runtime errors can prove rejection. Never accept a model's claim
            # that authentication failed. Some gateways hide these errors: fail closed.
            native = json.dumps(evidence["provider_errors"]) + actual["stderr"]
            denied = auth_rejected(evidence, actual["stderr"])
            result["assertions"] = [{"name": "unauthenticated MCP rejected", "passed": denied and not evidence["calls"],
                "expected": "native MCP authorization error and zero tool execution", "actual": native,
                "error_category": "mcp"}]
            result.update(status="PASS" if denied and not evidence["calls"] else "FAIL",
                          error="" if denied else "No native evidence of MCP authorization rejection", error_category="mcp")
        elif evidence["provider_errors"]:
            raise InfrastructureError("OpenCode/LLM provider error: " + json.dumps(evidence["provider_errors"]))
        elif actual["interrupted"] or actual["exit_code"]:
            result.update(error=actual["interrupted"] or f"OpenCode exit {actual['exit_code']}", error_category="agent")
        else:
            result["assertions"] = validate(case, evidence, bindings)
            failures = [item for item in result["assertions"] if not item["passed"]]
            if failures:
                result.update(error="; ".join(item["name"] for item in failures), error_category=failures[0]["error_category"])
            else:
                result["status"] = "PASS"
    except InfrastructureError as exc:
        result.update(status="ERROR", error=str(exc), error_category="llm_or_runtime")
    except EvidenceError as exc:
        result.update(error=str(exc), error_category="agent")
    result["cleanup"] = cleanup_owned(case, result["tool_calls"], executable, runtime, child_env, folder, redactor)
    if any(not item["passed"] for item in result["cleanup"]):
        result["cleanup_error"] = "Owned sandbox cleanup failed; see cleanup events"
        if result["status"] != "ERROR":
            result.update(status="FAIL", error=result["cleanup_error"], error_category="mcp")
    result["duration_seconds"] = round(time.monotonic() - started, 3)
    (folder / "result.json").write_text(json.dumps(redactor.clean(result), ensure_ascii=False, indent=2))
    return result


def quality_gate(cases: list[dict]) -> int:
    if any(case["status"] == "ERROR" for case in cases):
        return 2
    required = [case for case in cases if case["required"]]
    selected = required or [case for case in cases if case["status"] != "SKIPPED"]
    return 0 if selected and all(case["status"] == "PASS" for case in selected) else 1


def annotation_message(report: dict) -> str:
    """Public CI diagnostics: never publish raw provider headers/body or tool output."""
    message = report.get("infrastructure_error", "")
    prefix = "OpenCode/LLM provider error: "
    if message.startswith(prefix):
        try:
            errors = json.loads(message[len(prefix):])
        except ValueError:
            return "OpenCode/LLM provider failed; see the private CI artifact for details"
        diagnostics = []
        for error in errors:
            name = re.sub(r"[^A-Za-z0-9_]", "", str(error.get("name") or error.get("type", "UnknownError")))[:64]
            data = error.get("data", {})
            status = error.get("status") or (data.get("statusCode") if isinstance(data, dict) else None)
            detail = str(error.get("message") or (data.get("message", "") if isinstance(data, dict) else ""))
            if type(status) is int and 100 <= status <= 599:
                name += f" HTTP {status}"
            if re.search(r"(?i)unauthorized|invalid api key|authentication|\b401\b", detail):
                name += " (authentication rejected)"
            elif re.search(r"(?i)fetch failed|ENOTFOUND|ECONNREFUSED|ETIMEDOUT|network|timed out", detail):
                name += " (network/connection failure)"
            diagnostics.append(name)
        return "OpenCode/LLM provider failed: " + ", ".join(diagnostics)
    if message:
        return message[:400]
    failed = [case for case in report["cases"] if case["required"] and case["status"] != "PASS"]
    return "Required MCP tests failed: " + ", ".join(case["id"] + " [" + case.get("error_category", "unknown") + "]" for case in failed)


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--suite", choices=["all", "integration", "automation", "acceptance"], default="all")
    parser.add_argument("--case", action="append", default=[])
    parser.add_argument("--output-dir", type=Path)
    parser.add_argument("--scenario-pack", type=Path, help="Verified frozen input-only specification pack")
    args = parser.parse_args(argv)
    run_id = datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ-") + uuid.uuid4().hex[:8]
    folder = (args.output_dir or MODULE / "reports" / run_id).resolve()
    if folder.exists():
        parser.error("Use a fresh output directory for each run")
    env = dict(os.environ)
    redactor = Redactor([env.get("LLM_API_KEY"), env.get("MCP_ACCESS_TOKEN")])
    try:
        folder.mkdir(parents=True)
    except OSError as exc:
        print(redactor.text(f"Cannot create report directory: {exc}"), file=sys.stderr)
        return 2
    report = {"run_id": run_id, "status": "ERROR", "exit_code": 2, "cases": [],
              "model": env.get("LLM_MODEL"), "scope": "MCP only; no unit/UI/code review", "started_at": datetime.now(UTC).isoformat()}
    started, cases = time.monotonic(), []
    try:
        cases, manifest = load_cases(args.suite, args.case, args.scenario_pack)
        report["scenario_sha256"] = manifest
        (folder / "selected-scenarios.json").write_text(json.dumps(cases, ensure_ascii=False, indent=2) + "\n")
        if args.scenario_pack is not None:
            report["test_design"] = {"mode": "specification-based", "pack": str(args.scenario_pack),
                                     "manifest_sha256": manifest["frozen_manifest"],
                                     "scope": "Expectations compiled from frozen requirements and inputs before execution"}
            shutil.copytree(args.scenario_pack, folder / "scenario-pack")
        source_files = [*MODULE.glob("scripts/*.py"), MODULE / "opencode.json", *MODULE.glob("agents/*.md")]
        report["module_sha256"] = {str(file.relative_to(MODULE)): hashlib.sha256(file.read_bytes()).hexdigest() for file in source_files}
        url, health = target(env)
        for name in ["LLM_API_KEY", "LLM_BASE_URL", "LLM_MODEL"]:
            if not env.get(name):
                raise InfrastructureError(f"Missing environment variable: {name}")
        llm = urlsplit(env["LLM_BASE_URL"])
        if llm.scheme != "https" or llm.username or llm.password or llm.query:
            raise InfrastructureError("LLM_BASE_URL must use HTTPS without embedded credentials")
        if not 1 <= int(env.get("MAX_LLM_STEPS", "20")) <= 30 or not 1 <= int(env.get("TEST_TIMEOUT_SECONDS", "120")) <= 600:
            raise InfrastructureError("Invalid runtime time/model-step budget")
        executable = shutil.which("opencode")
        if executable is None:
            raise InfrastructureError("OpenCode CLI is missing")
        report["target"] = url
        headers = {"Authorization": "Bearer " + env["MCP_ACCESS_TOKEN"]} if env.get("MCP_ACCESS_TOKEN") else {}
        with httpx.Client(timeout=3, follow_redirects=False) as client:
            deadline = time.monotonic() + 30
            while True:
                try:
                    response = client.get(health, headers=headers)
                    if response.status_code == 200 and response.json().get("status") == "ok":
                        break
                except (httpx.HTTPError, ValueError, AttributeError):
                    pass
                if time.monotonic() > deadline:
                    raise InfrastructureError("Sandbox health/readiness failed after 30 seconds")
                time.sleep(0.2)
        report["health"] = {"status": "ok", "url": health}
        # Isolated state prevents reuse of a server that was started without the current key.
        private_root = ROOT / ".run/mcp-testing"
        private_root.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(prefix=run_id + "-", dir=private_root) as tmp:
            runtime = Path(tmp)
            for kind in ["DATA", "STATE", "CONFIG", "CACHE"]:
                env[f"XDG_{kind}_HOME"] = str(runtime / "preflight-state" / kind.lower())
            for name in ["OPENCODE_CONFIG", "OPENCODE_CONFIG_CONTENT", "VIETTEL_API_KEY", "OPENAI_API_KEY", "CODEX_API_KEY"]:
                env.pop(name, None)
            check = subprocess.run([executable, "--version"], env=env, capture_output=True, text=True, timeout=15, check=False)
            if check.returncode or check.stdout.strip() != "opencode v" + VERSION:
                raise InfrastructureError(f"Unsupported OpenCode version; expected {VERSION}")
            report["opencode_version"] = VERSION
            # Native mcp.list/API returns an empty inventory before a run activates its
            # project in 2.4.5. Do not mistake it for discovery evidence. The first
            # integration scenario proves initialization/discovery through actual tools.
            report["mcp_discovery"] = "OpenCode native discovery during each agent run; validated by tool events"
            for case in cases:
                print(f"RUN {case['id']}", flush=True)
                result = run_case(case, executable, runtime, env, folder / case["id"], redactor, run_id)
                report["cases"].append(result)
                print(f"{result['status']} {case['id']}", flush=True)
                if result["status"] == "ERROR":
                    raise InfrastructureError(result["error"])
                report.update(exit_code=1, status="RUNNING", duration_seconds=round(time.monotonic() - started, 3))
                write_reports(folder, report, redactor)
        _, after = load_cases(args.suite, args.case, args.scenario_pack)
        if after != manifest:
            raise InfrastructureError("Scenario files changed during execution")
        report["exit_code"] = quality_gate(report["cases"])
        report["status"] = "PASS" if report["exit_code"] == 0 else "FAIL"
    except (InfrastructureError, OSError, ValueError, TypeError, KeyError, subprocess.TimeoutExpired, httpx.HTTPError) as exc:
        report.update(exit_code=2, status="ERROR", infrastructure_error=redactor.text(str(exc)))
        completed = {case["id"] for case in report["cases"]}
        for case in cases:
            if case["id"] not in completed:
                report["cases"].append({"id": case["id"], "category": case["category"], "required": case["required"],
                    "status": "ERROR" if not completed else "SKIPPED", "error_category": "infrastructure",
                    "error": "Not executed: " + report["infrastructure_error"]})
    finally:
        report.update(duration_seconds=round(time.monotonic() - started, 3), finished_at=datetime.now(UTC).isoformat())
        write_reports(folder, report, redactor)
        print(f"{report['status']} (exit {report['exit_code']}): {folder / 'summary.md'}", flush=True)
        if report["exit_code"] and os.environ.get("GITHUB_ACTIONS") == "true":
            message = redactor.text(annotation_message(report)).replace("%", "%25").replace("\r", "%0D").replace("\n", "%0A")
            print("::error title=OpenCode MCP testing::" + message, flush=True)
    return report["exit_code"]


if __name__ == "__main__":
    raise SystemExit(main())
