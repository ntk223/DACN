"""Local/CI pipeline: quality → core → Docker integration → application workloads."""
from __future__ import annotations

import argparse
import hashlib
import importlib.metadata
import json
import os
import platform
import shutil
import signal
import socket
import sqlite3
import subprocess
import sys
import time
import traceback
import uuid
from datetime import UTC, datetime
from pathlib import Path

from test_report import junit_result, workload_result, write_summary

ROOT = Path(__file__).resolve().parents[1]


class Blocked(RuntimeError):
    """An infrastructure prerequisite is missing; this must never count as PASS."""


class Pipeline:
    def __init__(self, args):
        self.args = args
        run_id = datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ-") + uuid.uuid4().hex[:8]
        self.folder = (args.output_dir or ROOT / "artifacts" / run_id).resolve()
        self.folder.mkdir(parents=True, exist_ok=False)
        self.env = {k: v for k, v in os.environ.items() if not k.startswith("SANDBOX_KIT_")}
        self.env.update({"PYTHONPATH": str(ROOT / "src"), "PYTHONUNBUFFERED": "1",
                         "SANDBOX_KIT_PROVIDER": "fake", "SANDBOX_KIT_SANDBOX_IMAGE": args.image,
                         "SANDBOX_KIT_TEST_ARTIFACT_DIR": str(self.folder / "integration")})
        self.client = None
        self.gateway = None
        self.gateway_data = self.folder / "gateway" / "data"
        self.current_log = None
        self.report = {"run_id": run_id, "suite": args.suite, "status": "FAIL", "stages": [],
                       "started_at": datetime.now(UTC).isoformat(), "metadata": {
                           "python": sys.version, "platform": platform.platform(),
                           "commit": self.git("rev-parse", "HEAD"),
                           "dirty": bool(self.git("status", "--porcelain")),
                           "image": args.image, "packages": self.packages(),
                           "test_scope": "backend-mcp",
                           "excluded_pytest_files": ["tests/test_admin_ui.py"]}}
        self.source_manifest()

    def source_manifest(self):
        paths = ["src", "tests", "web/src", "web/package.json", "web/package-lock.json", "examples",
                 "scripts/verify.py", "scripts/test_report.py", "scripts/demo_e2e.py", "scripts/demo_express.py",
                 "scripts/demo_python_api.py", "scripts/demo_opencode.py", "scripts/agent_ci.py", "scripts/agent_mcp_relay.py",
                 "scripts/generate_test_scenarios.py", "scripts/mcp_regression.py", "scripts/ci_quality_gate.py",
                 "mcp-testing", "pyproject.toml", "uv.lock", ".python-version", ".github",
                 "docs/testing/required-tests.json", "sandbox-image/Dockerfile"]
        result = subprocess.run(["git", "ls-files", "-z", "--cached", "--others", "--exclude-standard", "--", *paths],
                                cwd=ROOT, capture_output=True, check=True)
        manifest = {name: hashlib.sha256((ROOT / name).read_bytes()).hexdigest()
                    for name in sorted(set(filter(None, result.stdout.decode().split("\0"))))
                    if (ROOT / name).is_file()}
        digest = hashlib.sha256(json.dumps(manifest, sort_keys=True).encode()).hexdigest()
        (self.folder / "source-manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")
        self.report["metadata"]["source_sha256"] = digest

    @staticmethod
    def git(*args):
        result = subprocess.run(["git", *args], cwd=ROOT, text=True, capture_output=True, check=False)
        return result.stdout.strip() if result.returncode == 0 else "unknown"

    @staticmethod
    def packages():
        versions = {}
        for name in ["fastapi", "uvicorn", "mcp", "grpcio", "protobuf", "docker", "pytest", "ruff"]:
            try:
                versions[name] = importlib.metadata.version(name)
            except importlib.metadata.PackageNotFoundError:
                versions[name] = "missing"
        return versions

    def command(self, argv, *, cwd=ROOT, timeout=300):
        with self.current_log.open("a") as log:
            log.write("COMMAND " + json.dumps([str(x) for x in argv]) + "\n")
            log.flush()
            process = subprocess.Popen(argv, cwd=cwd, env=self.env, stdin=subprocess.DEVNULL,
                                       stdout=log, stderr=subprocess.STDOUT, start_new_session=True)
            try:
                code = process.wait(timeout=timeout)
            except BaseException:
                os.killpg(process.pid, signal.SIGTERM)
                try:
                    process.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    os.killpg(process.pid, signal.SIGKILL)
                    process.wait(timeout=5)
                raise
        if code:
            raise RuntimeError(f"Command exited {code}; see {self.current_log.relative_to(self.folder)}")

    def stage(self, name, fn, *, always=False):
        result = {"name": name, "status": "NOT_RUN"}
        if not always and any(s["status"] != "PASS" for s in self.report["stages"]):
            result["error"] = "A required preceding step did not pass"
            self.report["stages"].append(result)
            write_summary(self.folder, self.report)
            return
        self.current_log = self.folder / "logs" / f"{name}.log"
        self.current_log.parent.mkdir(parents=True, exist_ok=True)
        self.current_log.touch()
        result["log"] = str(self.current_log.relative_to(self.folder))
        tick = time.monotonic()
        print(f"RUN {name}", flush=True)
        try:
            metrics = fn()
            result["status"] = "PASS"
            if metrics is not None:
                result["metrics"] = metrics
                if metrics.get("status") != "PASS":
                    result["status"] = "FAIL"
                    result["error"] = "Artifact validation failed (skip/error/missing required case or invalid counts)"
        except Blocked as exc:
            result.update(status="BLOCKED", error=str(exc))
        except Exception as exc:  # noqa: BLE001 — stage failures must leave a readable report
            result.update(status="FAIL", error=f"{type(exc).__name__}: {exc}")
            with self.current_log.open("a") as log:
                log.write(traceback.format_exc())
        finally:
            result["duration_seconds"] = round(time.monotonic() - tick, 3)
            self.report["stages"].append(result)
            write_summary(self.folder, self.report)
        print(f"{result['status']} {name}", flush=True)

    def frontend(self):
        if not shutil.which("npm"):
            raise Blocked("Node/npm is required to build the frontend")
        self.command(["node", "--version"])
        self.command(["npm", "ci"], cwd=ROOT / "web", timeout=180)
        self.command(["npm", "run", "build"], cwd=ROOT / "web", timeout=120)

    def quality(self):
        paths = ["src", "tests", "examples/python-api", "scripts/verify.py", "scripts/test_report.py",
                 "scripts/demo_e2e.py", "scripts/demo_express.py", "scripts/demo_python_api.py", "scripts/demo_opencode.py",
                 "scripts/agent_ci.py", "scripts/agent_mcp_relay.py", "scripts/generate_test_scenarios.py",
                 "scripts/mcp_regression.py", "scripts/ci_quality_gate.py", "mcp-testing/scripts"]
        self.command([sys.executable, "-m", "ruff", "check", *paths], timeout=60)
        self.frontend()

    def pytest(self, group):
        folder = self.folder / group
        folder.mkdir(parents=True, exist_ok=True)
        xml = folder / "pytest.xml"
        code_error = None
        try:
            self.command([sys.executable, "-m", "pytest", "tests/", "-q", "-m",
                          "not docker" if group == "core" else "docker", "--strict-infrastructure",
                          "--ignore=tests/test_admin_ui.py",
                          f"--junitxml={xml}", f"--basetemp={folder / 'tmp'}"], timeout=300)
        except RuntimeError as exc:
            code_error = exc
        if not xml.exists():
            raise code_error or RuntimeError("Pytest produced no JUnit report")
        required = json.loads((ROOT / "docs/testing/required-tests.json").read_text())[group]
        result = junit_result(xml, required)
        if code_error:
            result.update(status="FAIL", command_error=str(code_error))
        return result

    def docker(self):
        try:
            import docker
            self.client = docker.from_env(timeout=15)
            self.client.ping()
        except Exception as exc:
            raise Blocked(f"Docker daemon unavailable: {exc}") from exc
        if not shutil.which("docker"):
            raise Blocked("Docker CLI is missing")
        if not self.args.no_build_image:
            self.command(["docker", "build", "-t", self.args.image,
                          "-f", "sandbox-image/Dockerfile", "."], timeout=600)
        try:
            image = self.client.images.get(self.args.image)
        except Exception as exc:
            raise Blocked(f"Sandbox image unavailable: {self.args.image}") from exc
        self.report["metadata"].update(image_id=image.id, docker=self.client.version()["Version"])

    def start_gateway(self):
        import httpx
        folder = self.gateway_data.parent
        folder.mkdir(parents=True, exist_ok=True)
        with socket.socket() as sock:
            sock.bind(("127.0.0.1", 0))
            port = sock.getsockname()[1]
        self.base_url = f"http://127.0.0.1:{port}"
        env = dict(self.env, SANDBOX_KIT_PROVIDER="docker", SANDBOX_KIT_DATA_DIR=str(self.gateway_data),
                   SANDBOX_KIT_HOST="127.0.0.1", SANDBOX_KIT_PORT=str(port),
                   SANDBOX_KIT_POLICY_MODE="enforce", SANDBOX_KIT_POLICY_LAYER2_MODE="audit",
                   SANDBOX_KIT_ORPHAN_CLEANUP_ENABLED="false")
        with (folder / "server.log").open("w") as log:
            self.gateway = subprocess.Popen([sys.executable, "-m", "sandbox_kit_clone.main"], cwd=ROOT,
                                            env=env, stdout=log, stderr=subprocess.STDOUT,
                                            stdin=subprocess.DEVNULL, start_new_session=True)
        self.report["metadata"]["gateway"] = {"pid": self.gateway.pid, "url": self.base_url}
        deadline = time.monotonic() + 30
        while time.monotonic() < deadline:
            if self.gateway.poll() is not None:
                raise RuntimeError("Private gateway exited during startup; see gateway/server.log")
            try:
                if httpx.get(self.base_url + "/health", timeout=1).status_code == 200:
                    return
            except httpx.HTTPError:
                pass
            time.sleep(0.1)
        raise TimeoutError("Private gateway readiness exceeded 30 seconds")

    def workload(self, kind):
        folder = self.folder / kind
        self.command([sys.executable, f"scripts/demo_{kind}.py", "--mcp-url", self.base_url + "/mcp/",
                      "--output-dir", str(folder)], timeout=600)
        report = json.loads((folder / "report.json").read_text())
        metrics = workload_result(folder / "test-results.json", 22 if kind == "express" else 88)
        if report["status"] != "PASS":
            metrics["status"] = "FAIL"
        return metrics

    def agent(self):
        if not shutil.which("codex"):
            raise Blocked("Codex CLI is missing; deterministic SDK tests cannot substitute for agent evidence")
        self.command(["codex", "login", "status"], timeout=15)
        folder = self.folder / "agent"
        self.command([sys.executable, "scripts/demo_e2e.py", "--driver", "codex", "--output-dir", str(folder)],
                     timeout=360)
        report = json.loads((folder / "report.json").read_text())
        return {"status": report["status"], "category": "conditions", "total": report["total"],
                "passed": report["passed"], "failed": report["total"] - report["passed"],
                "tool_calls": report["tool_calls"]}

    def cleanup(self):
        if self.gateway is not None:
            self.gateway.terminate()
            try:
                self.gateway.wait(timeout=15)
            except subprocess.TimeoutExpired:
                self.gateway.kill()
                self.gateway.wait(timeout=5)
        if self.client is None:
            return
        owned = set()
        registry = self.folder / "integration" / "owned-sessions.jsonl"
        if registry.exists():
            owned.update(json.loads(line)["session_id"] for line in registry.read_text().splitlines())
        for db in [self.gateway_data / "system.sqlite",
                   self.folder / "integration/mcp-e2e/data/system.sqlite",
                   self.folder / "agent/data/system.sqlite"]:
            if db.exists():
                with sqlite3.connect(f"{db.as_uri()}?mode=ro", uri=True) as conn:
                    owned.update(row[0] for row in conn.execute("SELECT session_id FROM sessions"))
        removed = []
        for sid in sorted(owned):
            for container in self.client.containers.list(all=True,
                    filters={"label": f"sandbox-kit.session={sid}"}):
                removed.append(container.name)
                container.remove(force=True)
            for volume in self.client.volumes.list(filters={"label": f"sandbox-kit.session={sid}"}):
                removed.append(volume.name)
                volume.remove()
        self.report["cleanup"] = {"owned_sessions": len(owned), "fallback_removed": removed}
        self.client.close()

    def run(self):
        print(f"Pipeline artifacts: {self.folder}", flush=True)
        try:
            if self.args.suite in ("all", "quality", "autotest"):
                self.stage("quality", self.quality)
            if self.args.suite in ("all", "core", "autotest"):
                self.stage("core", lambda: self.pytest("core"))
            if self.args.suite in ("all", "integration", "agent"):
                self.stage("docker", self.docker)
            if self.args.suite in ("all", "integration"):
                self.stage("integration", lambda: self.pytest("integration"))
                self.stage("gateway", self.start_gateway)
                self.stage("express", lambda: self.workload("express"))
                self.stage("python_api", lambda: self.workload("python_api"))
            if self.args.suite == "agent" or (self.args.suite == "all" and self.args.agent):
                self.stage("agent", self.agent)
        finally:
            self.stage("cleanup", self.cleanup, always=True)
            self.report["finished_at"] = datetime.now(UTC).isoformat()
            write_summary(self.folder, self.report)
        print(f"{self.report['status']}: {self.folder / 'summary.md'}", flush=True)
        return 0 if self.report["status"] == "PASS" else 1


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--suite", choices=["all", "autotest", "quality", "core", "integration", "agent"], default="all")
    parser.add_argument("--output-dir", type=Path)
    parser.add_argument("--image", default="sandbox-kit/sandbox:w2")
    parser.add_argument("--no-build-image", action="store_true", help="Use an existing image; fail if unavailable")
    parser.add_argument("--agent", action="store_true", help="Include real agent E2E in the full pipeline")
    args = parser.parse_args()
    return Pipeline(args).run()


if __name__ == "__main__":
    raise SystemExit(main())
