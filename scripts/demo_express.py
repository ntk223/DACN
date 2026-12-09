"""Write the Express example through MCP, install/run/test in Docker and retain evidence."""
from __future__ import annotations

import argparse
import asyncio
import json
import time
import traceback
import uuid
from datetime import UTC, datetime
from pathlib import Path

import httpx
from demo_e2e import payload
from mcp import ClientSession
from mcp.client.streamable_http import streamable_http_client

ROOT = Path(__file__).resolve().parents[1]
EXAMPLE = ROOT / "examples" / "express-api"


async def run(url: str, folder: Path, report: dict) -> None:
    calls = report["calls"]
    async with httpx.AsyncClient(timeout=360, follow_redirects=True) as http:  # noqa: SIM117
        async with streamable_http_client(url, http_client=http) as (read, write, _), \
                ClientSession(read, write) as mcp:
            await mcp.initialize()

            async def call(tool: str, **arguments) -> dict:
                started = datetime.now(UTC).isoformat()
                tick = time.monotonic()
                result = payload(await mcp.call_tool(tool, arguments))
                entry = {"sequence": len(calls) + 1, "started_at": started,
                         "duration_ms": round((time.monotonic() - tick) * 1000),
                         "tool": tool, "arguments": arguments, "result": result}
                calls.append(entry)
                with (folder / "tool-calls.jsonl").open("a", encoding="utf-8") as log:
                    log.write(json.dumps(entry, ensure_ascii=False) + "\n")
                print(f"{len(calls):02d} {tool}: {'ERROR' if 'error' in result else 'OK'}", flush=True)
                if "error" in result:
                    raise RuntimeError(f"{tool}: {result['error']}")
                return result

            created = await call("workspace_create", name=f"Express API demo {folder.name}")
            report.update(created)
            sid = created["session_id"]
            files = ["package.json", "package-lock.json", "app.js", "server.js",
                     "test/api.test.js", "setup-node.sh"]
            for name in files:
                await call("file_write", session_id=sid, path=name,
                           content=(EXAMPLE / name).read_text())
            started = await call("sandbox_start", session_id=sid, ttl_seconds=1800)
            report["sandbox_id"] = started["sandbox_id"]
            try:
                setup = await call("command_run", session_id=sid, command="sh setup-node.sh",
                                   timeout_seconds=300)
                (folder / "setup.log").write_text(setup.get("stdout", "") + setup.get("stderr", ""))
                if setup.get("exit_code") != 0 or setup.get("timed_out"):
                    raise RuntimeError("Node setup failed; see setup.log")
                install = await call("command_run", session_id=sid,
                                     command="export PATH=/tmp/skc-node/bin:$PATH; "
                                             "npm ci --ignore-scripts --no-audit --no-fund",
                                     timeout_seconds=180)
                (folder / "npm-install.log").write_text(install.get("stdout", "") + install.get("stderr", ""))
                if install.get("exit_code") != 0 or install.get("timed_out"):
                    raise RuntimeError("npm install failed; see npm-install.log")
                tested = await call("command_run", session_id=sid,
                                    command="export PATH=/tmp/skc-node/bin:$PATH; npm test",
                                    timeout_seconds=90)
                (folder / "test-output.txt").write_text(tested.get("stdout", "") + tested.get("stderr", ""))
                print(tested.get("stdout", ""), flush=True)
                pulled = await call("sync_pull", session_id=sid)
                if pulled.get("failures"):
                    raise RuntimeError(f"Pull failures: {pulled['failures']}")
                for name in ["test-results.json", "package-lock.json"]:
                    readback = await call("file_read", session_id=sid, path=name)
                    (folder / name).write_text(readback["content"])
                tests = json.loads((folder / "test-results.json").read_text())
                report["tests"] = tests
                report["command_exit_code"] = tested.get("exit_code")
                if tested.get("exit_code") != 0 or tested.get("timed_out") or tests["failed"] != 0:
                    raise RuntimeError("Express API tests failed")
                if tests["total"] != 22 or not tests["runtime"]["docker"]:
                    raise RuntimeError("Expected 22 real Docker tests")
            finally:
                await call("sandbox_stop", session_id=sid, force=False)
            stored = await call("file_read", session_id=sid, path="test-results.json")
            if json.loads(stored["content"]) != tests:
                raise RuntimeError("Test results changed after sandbox stop")
            listing = await call("file_list", session_id=sid)
            if any(f["path"].startswith("node_modules/") for f in listing["files"]):
                raise RuntimeError("Dependencies must not be stored in VFS")
            report["vfs_files"] = [f["path"] for f in listing["files"]]
            report["status"] = "PASS"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mcp-url", default="http://127.0.0.1:8000/mcp/")
    parser.add_argument("--output-dir", type=Path)
    args = parser.parse_args()
    name = datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ-") + uuid.uuid4().hex[:8]
    folder = (args.output_dir or ROOT / ".run" / "express-demo" / name).resolve()
    folder.mkdir(parents=True, exist_ok=False)
    report = {"status": "FAIL", "mcp_url": args.mcp_url, "calls": [],
              "started_at": datetime.now(UTC).isoformat()}
    try:
        asyncio.run(run(args.mcp_url, folder, report))
    except Exception as exc:  # noqa: BLE001 — save evidence even when setup/HTTP/test fails
        report["error"] = f"{type(exc).__name__}: {exc}"
        (folder / "failure.log").write_text(traceback.format_exc())
        print(report["error"], flush=True)
    finally:
        (folder / "report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2))
        print(f"{report['status']}: {folder}", flush=True)
    return 0 if report["status"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
