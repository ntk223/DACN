"""Run OpenCode/Viettel against a private Docker gateway and independently verify AG-01.

Prefer VIETTEL_API_KEY; otherwise use the matching saved OpenCode provider credential.
Keys stay in process memory/environment, never in prompts or generated config/artifacts.
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import signal
import subprocess
import sys
import uuid
from datetime import UTC, datetime
from pathlib import Path

from agent_ci import finalize, prepare, save_report
from demo_e2e import ROOT

BASE_URL = "https://netmind.viettel.vn/gateway/v1"
MODEL = "viettel/glm-5.3-flash"


def credential() -> tuple[str, str]:
    value = os.environ.get("VIETTEL_API_KEY", "")
    if value:
        return value, "VIETTEL_API_KEY"
    config_root = Path(os.environ.get("XDG_CONFIG_HOME", str(Path.home() / ".config")))
    config = config_root / "opencode/opencode.json"
    if config.is_file():
        provider = json.loads(config.read_text()).get("providers", {}).get("viettel", {})
        settings = provider.get("settings", {})
        # Never reuse a credential configured for a different endpoint.
        if settings.get("baseURL", "").rstrip("/") == BASE_URL:
            value = settings.get("apiKey", "")
            if value.startswith("{env:") and value.endswith("}"):
                value = os.environ.get(value[5:-1], "")
            if value and value not in {"sk-....", "..."}:
                return value, "saved OpenCode viettel provider"
    raise RuntimeError("Missing Viettel credential; configure VIETTEL_API_KEY before running")


def redact_logs(directory: Path, key: str) -> None:
    for name in ["agent-events.jsonl", "agent-stderr.log"]:
        log = directory / name
        if log.exists():
            content = log.read_text(errors="replace")
            log.write_text(content.replace(key, "[REDACTED]"), encoding="utf-8")


def run_agent(executable: str, directory: Path, key: str, timeout: int) -> str:
    config = json.loads((ROOT / "examples/viettel-agent/opencode.json").read_text())
    state = json.loads((directory / "state.json").read_text())
    config["mcp"]["servers"]["e2e"] = {
        "type": "local", "protocol": "legacy", "codemode": False,
        "command": ["env", "-u", "VIETTEL_API_KEY", sys.executable,
                    str(ROOT / "scripts/agent_mcp_relay.py"), "--url", state["base_url"] + "/mcp/",
                    "--audit", str(directory / "mcp-audit.jsonl")],
        "timeout": {"startup": 30000, "catalog": 30000, "execution": 120000}}
    workdir = directory / "agent-work"
    (workdir / "opencode.json").write_text(json.dumps(config, indent=2) + "\n")
    env = dict(os.environ)
    for variable in ["OPENAI_API_KEY", "CODEX_API_KEY", "OPENCODE_CONFIG", "OPENCODE_CONFIG_CONTENT"]:
        env.pop(variable, None)
    # A private server must receive the current key, rather than reuse an older background service.
    env["VIETTEL_API_KEY"] = key
    for kind in ["DATA", "STATE", "CONFIG", "CACHE"]:
        env[f"XDG_{kind}_HOME"] = str(ROOT / ".run/opencode-state" / directory.name / kind.lower())
    command = [executable, "run", "--standalone", "--archived", "--format", "json",
               "--model", MODEL, (directory / "prompt.txt").read_text()]
    with (directory / "agent-events.jsonl").open("w") as out, \
            (directory / "agent-stderr.log").open("w") as err:
        process = subprocess.Popen(command, cwd=workdir, env=env, stdin=subprocess.DEVNULL,
                                   stdout=out, stderr=err, start_new_session=True)
        try:
            code = process.wait(timeout=timeout)
        except subprocess.TimeoutExpired:
            os.killpg(process.pid, signal.SIGTERM)
            try:
                process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                os.killpg(process.pid, signal.SIGKILL)
                process.wait(timeout=5)
            return "timeout"
        finally:
            redact_logs(directory, key)
    (directory / "agent-exit.json").write_text(json.dumps({"exit_code": code}) + "\n")
    # Some CLI versions return exit 0 after emitting a provider error as a JSON event.
    for line in (directory / "agent-events.jsonl").read_text().splitlines():
        try:
            event = json.loads(line)
        except ValueError:
            continue
        if event.get("type") == "error":
            return "provider-error"
    return "success" if code == 0 else "failure"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", type=Path)
    parser.add_argument("--image", default="sandbox-kit/sandbox:w2")
    parser.add_argument("--timeout", type=int, default=420)
    args = parser.parse_args()
    tag = datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ-") + uuid.uuid4().hex[:8]
    directory = (args.output_dir or ROOT / "artifacts/opencode" / tag).resolve()
    if directory.exists():
        parser.error("Output directory already exists; use a new directory for each run")
    key = ""
    try:
        key, source = credential()
        executable = shutil.which("opencode")
        if executable is None:
            raise RuntimeError("OpenCode CLI is missing")
    except (RuntimeError, ValueError) as exc:
        directory.mkdir(parents=True, exist_ok=False)
        save_report(directory, {"status": "BLOCKED", "driver": "opencode", "errors": [str(exc)]})
        print(f"BLOCKED: {directory / 'report.md'}")
        return 1
    outcome = "not-run"
    try:
        if prepare(directory, args.image, "opencode") == 0:
            report_path = directory / "report.json"
            report = json.loads(report_path.read_text())
            report.update(model=MODEL, upstream_model="zai-org/GLM-5.3-Flash", credential_source=source)
            save_report(directory, report)
            print(f"Running OpenCode {MODEL}; logs: {directory}", flush=True)
            outcome = run_agent(executable, directory, key, args.timeout)
    except Exception as exc:  # noqa: BLE001 — always finalize the isolated gateway after runner errors
        safe_error = f"{type(exc).__name__}: {exc}".replace(key, "[REDACTED]")
        (directory / "runner-error.txt").write_text(safe_error + "\n")
        outcome = "runner-error"
    print(f"OpenCode outcome: {outcome}", flush=True)
    return finalize(directory, outcome, "opencode")


if __name__ == "__main__":
    raise SystemExit(main())
