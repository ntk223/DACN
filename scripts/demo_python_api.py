"""Start a Python API in a Docker sandbox, run real HTTP tests and save MCP evidence."""
from __future__ import annotations

import argparse
import asyncio
import json
import subprocess
import time
import traceback
import uuid
from datetime import UTC, datetime
from pathlib import Path

import docker
import httpx
from demo_e2e import payload
from mcp import ClientSession
from mcp.client.streamable_http import streamable_http_client

ROOT = Path(__file__).resolve().parents[1]
EXAMPLE = ROOT / "examples" / "python-api"


async def run(args, folder: Path, report: dict) -> None:
    sid = None
    success = False
    async with (httpx.AsyncClient(timeout=360, follow_redirects=True) as http,
                streamable_http_client(args.mcp_url, http_client=http) as (read, write, _),
                ClientSession(read, write) as mcp):
        await mcp.initialize()

        async def call(tool, **arguments):
            entry = {"sequence": len(report["calls"]) + 1, "tool": tool,
                     "arguments": arguments, "started_at": datetime.now(UTC).isoformat()}
            tick = time.monotonic()
            try:
                value = payload(await mcp.call_tool(tool, arguments))
                entry["result"] = value
            except Exception as exc:
                entry["transport_error"] = f"{type(exc).__name__}: {exc}"
                raise
            finally:
                entry["duration_ms"] = round((time.monotonic() - tick) * 1000, 3)
                report["calls"].append(entry)
                with (folder / "tool-calls.jsonl").open("a", encoding="utf-8") as log:
                    log.write(json.dumps(entry, ensure_ascii=False) + "\n")
            print(f"{entry['sequence']:02d} {tool}", flush=True)
            if "error" in value:
                raise RuntimeError(f"{tool}: {value['error']}")
            return value

        try:
            created = await call("workspace_create", name=f"Python Inventory API {folder.name}")
            report.update(created)
            sid = created["session_id"]
            for name in ["app.py", "serve.py", "test_api.py", "requirements.txt", "requirements.lock"]:
                await call("file_write", session_id=sid, path=name, content=(EXAMPLE / name).read_text())
            started = await call("sandbox_start", session_id=sid, ttl_seconds=1800)
            report["sandbox_id"] = started["sandbox_id"]
            installed = await call("command_run", session_id=sid,
                                   command="python3 -m pip install --disable-pip-version-check --no-input "
                                           "--require-hashes -r requirements.lock", timeout_seconds=240)
            (folder / "install.log").write_text(installed.get("stdout", "") + installed.get("stderr", ""))
            if installed.get("exit_code") != 0 or installed.get("timed_out"):
                raise RuntimeError("Dependency installation failed; see install.log")
            command = "python3 test_api.py --port 8080" + (" --keep-running" if args.keep_running else "")
            tested = await call("command_run", session_id=sid, command=command, timeout_seconds=180)
            (folder / "test-output.txt").write_text(tested.get("stdout", "") + tested.get("stderr", ""))
            print(tested.get("stdout", ""), flush=True)
            pulled = await call("sync_pull", session_id=sid)
            if pulled.get("failures"):
                raise RuntimeError(f"Pull failures: {pulled['failures']}")
            for name in ["test-results.json", "runtime.json", "api-server.log"]:
                stored = await call("file_read", session_id=sid, path=name)
                (folder / name).write_text(stored["content"])
            tests = json.loads((folder / "test-results.json").read_text())
            report["tests"] = {key: value for key, value in tests.items() if key != "requests"}
            client = docker.from_env(timeout=10)
            try:
                container = client.containers.get(started["sandbox_id"])
                hostname = container.attrs["Config"]["Hostname"]
                if tests["runtime"]["hostname"] != hostname or not tests["runtime"]["docker"]:
                    raise RuntimeError("Test runtime does not match the actual Docker container")
            finally:
                client.close()
            if tested.get("exit_code") != 0 or tested.get("timed_out") or tests["status"] != "PASS":
                raise RuntimeError("API test suite failed; see test-results.json")
            if tests["total"] < 60 or tests["passed"] != tests["total"] or tests["skipped"]:
                raise RuntimeError("Expected at least 60 passing API scenarios, no skips")
            if args.keep_running:
                probe = await call("command_run", session_id=sid,
                                   command="curl --fail --silent --show-error http://127.0.0.1:8080/health "
                                           "&& printf '\\n' && curl --fail --silent --show-error "
                                           "http://127.0.0.1:8080/api/stats", timeout_seconds=15)
                if probe.get("exit_code") != 0:
                    raise RuntimeError("API is no longer running after test completion")
                (folder / "live-probe.txt").write_text(probe["stdout"])
                report["api_running"] = True
                report["api_url_inside_sandbox"] = "http://127.0.0.1:8080"
                report["sandbox_status"] = await call("sandbox_status", session_id=sid)
            else:
                await call("sandbox_stop", session_id=sid, force=False)
                stored = await call("file_read", session_id=sid, path="test-results.json")
                if json.loads(stored["content"]) != tests:
                    raise RuntimeError("Stored report changed after stop")
                report["api_running"] = False
            report["status"] = "PASS"
            success = True
        finally:
            if sid and report.get("sandbox_id") and not success:
                try:
                    await call("sandbox_stop", session_id=sid, force=False)
                except Exception as exc:  # noqa: BLE001 — report cleanup error without masking first failure
                    report["cleanup_error"] = str(exc)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mcp-url", default="http://127.0.0.1:8000/mcp/")
    parser.add_argument("--keep-running", action="store_true", help="Keep API alive until sandbox TTL expires")
    parser.add_argument("--output-dir", type=Path)
    args = parser.parse_args()
    name = datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ-") + uuid.uuid4().hex[:8]
    folder = (args.output_dir or ROOT / ".run" / "python-api" / name).resolve()
    folder.mkdir(parents=True, exist_ok=False)
    report = {"status": "FAIL", "mcp_url": args.mcp_url, "calls": [],
              "started_at": datetime.now(UTC).isoformat(),
              "commit": subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip()}
    try:
        asyncio.run(run(args, folder, report))
    except Exception as exc:  # noqa: BLE001 — save a report on setup, transport and test failures
        report["error"] = f"{type(exc).__name__}: {exc}"
        (folder / "failure.log").write_text(traceback.format_exc())
        print(report["error"], flush=True)
    finally:
        (folder / "report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2))
        print(f"{report['status']}: {folder}", flush=True)
    return 0 if report["status"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
