"""Prepare a private CI gateway, then independently verify agent MCP evidence and clean up.

Codex authentication belongs to openai/codex-action, never to this script or gateway.
The prepare/finalize split allows that action to own the actual agent invocation.
"""
from __future__ import annotations

import argparse
import json
import os
import signal
import socket
import subprocess
import sys
import time
import traceback
import uuid
from datetime import UTC, datetime
from pathlib import Path

import docker
import httpx
from demo_e2e import ROOT, TOOLS, cleanup, scenario_prompt, verify


def save_report(directory: Path, report: dict) -> None:
    checks = report.setdefault("checks", [])
    report.update(passed=sum(bool(check["passed"]) for check in checks), total=len(checks))
    (directory / "report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n")
    lines = ["# Agent E2E — AG-01", "", f"- Status: **{report['status']}**",
             f"- Driver: **{report.get('driver', 'codex')}**; provider: Docker",
             f"- Verifier: **{report['passed']}/{report['total']}** điều kiện",
             f"- MCP calls: {report.get('tool_calls', 0)}",
             f"- Run: `{report.get('run_id', 'not-started')}`", "",
             "| Điều kiện | Kết quả |", "| :--- | :--- |"]
    lines.extend(f"| {check['name']} | {'PASS' if check['passed'] else 'FAIL'} |" for check in checks)
    lines.extend(f"\nLỗi: {error}" for error in report.get("errors", []))
    lines.extend(["", "Chi tiết: report.json, tool-calls.json, mcp-audit.jsonl, server.log.",
                  "SDK relay smoke chỉ kiểm tra hạ tầng; không được tính là AI agent PASS."])
    (directory / "report.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


def process_identity(pid: int) -> str:
    # Linux runner: retain the process birth time, not merely a potentially reused PID.
    return Path(f"/proc/{pid}/stat").read_text().rsplit(")", 1)[1].split()[19]


def stop_gateway(state: dict) -> None:
    pid = state["pid"]
    try:
        if process_identity(pid) != state["process_identity"]:
            raise RuntimeError("Gateway PID was reused; refusing to signal a different process")
        os.killpg(pid, signal.SIGTERM)
        deadline = time.monotonic() + 15
        while time.monotonic() < deadline:
            stat = Path(f"/proc/{pid}/stat").read_text().rsplit(")", 1)[1].split()
            if stat[0] == "Z":
                return
            time.sleep(0.1)
        os.killpg(pid, signal.SIGKILL)
    except (FileNotFoundError, ProcessLookupError):
        return


def codex_config(directory: Path, base_url: str) -> dict[str, str]:
    config = {"approval_policy": '"never"', "features.shell_tool": "false",
              "features.multi_agent": "false", "features.apps": "false",
              "features.hooks": "false", "features.code_mode.enabled": "false",
              "web_search": '"disabled"', "mcp_servers.e2e.command": json.dumps(sys.executable),
              "mcp_servers.e2e.args": json.dumps([
                  str(ROOT / "scripts/agent_mcp_relay.py"), "--url", base_url + "/mcp/",
                  "--audit", str(directory / "mcp-audit.jsonl")]),
              "mcp_servers.e2e.required": "true", "mcp_servers.e2e.tool_timeout_sec": "120",
              "mcp_servers.e2e.enabled_tools": json.dumps(TOOLS)}
    for tool in TOOLS:
        config[f"mcp_servers.e2e.tools.{tool}.approval_mode"] = '"approve"'
    return config


def prepare(directory: Path, image: str, driver: str = "codex", *, gateway_command: list[str] | None = None) -> int:
    directory.mkdir(parents=True, exist_ok=False)
    run_id = datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ-") + uuid.uuid4().hex[:8]
    report = {"status": "RUNNING", "run_id": run_id, "driver": driver, "errors": [],
              "started_at": datetime.now(UTC).isoformat(), "checks": []}
    client = None
    try:
        client = docker.from_env(timeout=15)
        client.ping()
        report["image_id"] = client.images.get(image).id
        commit = subprocess.run(["git", "rev-parse", "HEAD"], cwd=ROOT, capture_output=True,
                                text=True, check=True).stdout.strip()
        report["commit"] = commit
        with socket.socket() as sock:
            sock.bind(("127.0.0.1", 0))
            port = sock.getsockname()[1]
        base_url = f"http://127.0.0.1:{port}"
        env = {key: value for key, value in os.environ.items()
               if not key.startswith("SANDBOX_KIT_") and key not in {
                   "OPENAI_API_KEY", "CODEX_API_KEY", "VIETTEL_API_KEY", "LLM_API_KEY", "MCP_ACCESS_TOKEN"}}
        env.update(PYTHONPATH=str(ROOT / "src"), PYTHONUNBUFFERED="1",
                   SANDBOX_KIT_PROVIDER="docker", SANDBOX_KIT_DATA_DIR=str(directory / "data"),
                   SANDBOX_KIT_HOST="127.0.0.1", SANDBOX_KIT_PORT=str(port),
                   SANDBOX_KIT_SANDBOX_IMAGE=image, SANDBOX_KIT_POLICY_MODE="enforce",
                   SANDBOX_KIT_POLICY_LAYER2_MODE="audit", SANDBOX_KIT_ORPHAN_CLEANUP_ENABLED="false")
        with (directory / "server.log").open("w") as log:
            process = subprocess.Popen(gateway_command or [sys.executable, "-m", "sandbox_kit_clone.main"], cwd=ROOT,
                                       env=env, stdin=subprocess.DEVNULL, stdout=log,
                                       stderr=subprocess.STDOUT, start_new_session=True)
        state = {"pid": process.pid, "process_identity": process_identity(process.pid),
                 "base_url": base_url, "run_id": run_id}
        (directory / "state.json").write_text(json.dumps(state, indent=2) + "\n")
        (directory / "agent-work").mkdir()
        (directory / "prompt.txt").write_text(scenario_prompt(run_id), encoding="utf-8")
        if driver == "codex":
            # Legacy Codex driver: OpenCode deployments need none of these files.
            codex_home = Path(os.environ.get("RUNNER_TEMP", str(directory))) / "sandbox-kit-codex"
            codex_home.mkdir(parents=True, exist_ok=False)
            config = codex_config(directory, base_url)
            (codex_home / "config.toml").write_text("\n".join(f"{key} = {value}" for key, value in config.items()) + "\n")
            arguments = json.dumps(["--ephemeral", "--skip-git-repo-check"])
            (directory / "codex-args.json").write_text(arguments + "\n")
        deadline = time.monotonic() + 30
        while time.monotonic() < deadline:
            if process.poll() is not None:
                raise RuntimeError("Private gateway exited; see server.log")
            try:
                if httpx.get(base_url + "/health", timeout=1).status_code == 200:
                    break
            except httpx.HTTPError:
                pass
            time.sleep(0.1)
        else:
            raise TimeoutError("Gateway readiness exceeded 30 seconds")
        if driver == "codex" and os.environ.get("GITHUB_OUTPUT"):
            with Path(os.environ["GITHUB_OUTPUT"]).open("a") as output:
                output.write(f"codex_args={arguments}\n")
                output.write(f"codex_home={codex_home}\n")
                output.write(f"workdir={directory / 'agent-work'}\n")
                output.write(f"output_file={directory / 'agent-final.txt'}\n")
        save_report(directory, report)
        print(f"Prepared private sandbox test gateway ({driver}): {directory}")
        return 0
    except Exception as exc:  # noqa: BLE001 — record infrastructure failures for the always-run finalizer
        report.update(status="BLOCKED", errors=[f"{type(exc).__name__}: {exc}"])
        (directory / "failure.log").write_text(traceback.format_exc())
        save_report(directory, report)
        return 1
    finally:
        if client is not None:
            client.close()


def finalize(directory: Path, outcome: str, driver: str = "codex") -> int:
    directory.mkdir(parents=True, exist_ok=True)
    report_path = directory / "report.json"
    report = json.loads(report_path.read_text()) if report_path.exists() else {
        "status": "FAIL", "errors": ["Preparation did not produce a report"], "checks": []}
    report.update(driver=driver, agent_outcome=outcome)
    if outcome != "success":
        report["errors"].append(f"Agent action did not succeed: {outcome or 'not-run'}")
    calls = []
    client = None
    state_path = directory / "state.json"
    state = json.loads(state_path.read_text()) if state_path.exists() else None
    try:
        if state is None:
            raise RuntimeError("Missing private gateway state")
        audit = directory / "mcp-audit.jsonl"
        calls = [json.loads(line) for line in audit.read_text().splitlines()]
        client = docker.from_env(timeout=15)
        client.ping()
        # Verify before fallback teardown: cleanup must never manufacture a successful stop.
        verify(calls, directory / "data", state["base_url"], state["run_id"], client, report["checks"])
    except Exception as exc:  # noqa: BLE001 — preserve evidence and perform teardown on every verifier failure
        report["errors"].append(f"Verification: {type(exc).__name__}: {exc}")
        (directory / "verification-failure.log").write_text(traceback.format_exc())
    finally:
        if state is not None:
            try:
                stop_gateway(state)
            except Exception as exc:  # noqa: BLE001 — continue Docker cleanup even if gateway teardown fails
                report["errors"].append(f"Gateway cleanup: {exc}")
        try:
            if client is None and (directory / "data/system.sqlite").exists():
                client = docker.from_env(timeout=15)
            if client is not None:
                cleanup(client, directory / "data")
        except Exception as exc:  # noqa: BLE001 — cleanup failure must fail the run and remain in its report
            report["errors"].append(f"Docker cleanup: {exc}")
        finally:
            if client is not None:
                client.close()
        checks = report["checks"]
        report.update(status="PASS" if len(checks) == 12 and all(c["passed"] for c in checks)
                      and not report["errors"] else "FAIL", tool_calls=len(calls),
                      finished_at=datetime.now(UTC).isoformat())
        (directory / "tool-calls.json").write_text(json.dumps(calls, ensure_ascii=False, indent=2) + "\n")
        save_report(directory, report)
        print(f"{report['status']}: {report['passed']}/{report['total']}; {directory / 'report.md'}")
    return 0 if report["status"] == "PASS" else 1


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=["prepare", "finalize", "blocked"])
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--image", default="sandbox-kit/sandbox:w2")
    parser.add_argument("--agent-outcome", default="not-run")
    parser.add_argument("--driver", choices=["codex", "sdk", "opencode"], default="codex")
    args = parser.parse_args()
    directory = args.output_dir.resolve()
    if args.mode == "prepare":
        return prepare(directory, args.image, args.driver)
    if args.mode == "finalize":
        return finalize(directory, args.agent_outcome, args.driver)
    directory.mkdir(parents=True, exist_ok=True)
    save_report(directory, {"status": "BLOCKED", "errors": [
        "Configure the OPENAI_API_KEY repository Actions secret before running Agent E2E."]})
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
