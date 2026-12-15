"""OpenCode designs input data without tools, MCP or repository access; freeze before testing."""
from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from urllib.parse import urlsplit

from generate_report import Redactor
from run_tests import MODULE, VERSION, command
from spec_suite import SPEC, bundle, digest, encoded, freeze
from validate_results import parse_events


def designer_config() -> dict:
    # Reuse only the pinned provider configuration, never the test agent or MCP configuration.
    template = json.loads((MODULE / "opencode.json").read_text())
    deny = [{"action": "*", "resource": "*", "effect": "deny"}]
    return {"$schema": template["$schema"], "model": "gateway/target", "providers": template["providers"],
            "default_agent": "case-designer", "permissions": deny,
            "agents": {"case-designer": {"mode": "primary", "steps": 2, "permissions": deny,
                        "description": "Design input-only black-box tests from an attached requirements bundle",
                        "system": (SPEC / "designer.md").read_text()}}}


def designer_env(env: dict, runtime: Path) -> dict:
    # No MCP token/URL, source PYTHONPATH, cached agent state or inherited OpenCode overrides.
    child = {name: env[name] for name in ["PATH", "LANG", "LC_ALL", "SSL_CERT_FILE", "SSL_CERT_DIR",
                                         "LLM_API_KEY", "LLM_BASE_URL", "LLM_MODEL"] if name in env}
    for kind in ["DATA", "STATE", "CONFIG", "CACHE"]:
        child[f"XDG_{kind}_HOME"] = str(runtime / "state" / kind.lower())
    return child


def accept_design(actual: dict) -> dict:
    evidence = parse_events(actual["events"])
    if actual["exit_code"] or actual["interrupted"] or evidence["provider_errors"]:
        raise ValueError("Designer runtime/provider failed; inspect redacted events and stderr")
    if evidence["calls"] or not evidence["completed"] or not isinstance(evidence["agent_output"], dict):
        raise ValueError("Designer must finish with structured JSON and zero tool calls")
    return evidence["agent_output"]


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--seed", type=int, default=20261210)
    args = parser.parse_args(argv)
    folder = args.output_dir.resolve()
    folder.mkdir(parents=True, exist_ok=False)
    env = dict(os.environ)
    redactor = Redactor([env.get("LLM_API_KEY")])
    try:
        for name in ["LLM_API_KEY", "LLM_BASE_URL", "LLM_MODEL"]:
            if not env.get(name):
                raise ValueError(f"Missing {name}")
        url = urlsplit(env["LLM_BASE_URL"])
        if url.scheme != "https" or url.username or url.password or url.query or url.fragment:
            raise ValueError("LLM_BASE_URL must be HTTPS without embedded credentials/query")
        executable = shutil.which("opencode")
        if not executable:
            raise ValueError("OpenCode CLI is missing")
        inputs = bundle(args.seed)
        # Outside the checkout: only the attachment and deny-all config are copied in.
        with tempfile.TemporaryDirectory(prefix="sandbox-spec-designer-") as tmp:
            runtime = Path(tmp)
            work = runtime / "work"
            work.mkdir()
            child = designer_env(env, runtime)
            version = subprocess.run([executable, "--version"], env=child, capture_output=True,
                                     text=True, timeout=15, check=True)
            if version.stdout.strip() != "opencode v" + VERSION:
                raise ValueError("Unsupported OpenCode version")
            (work / "opencode.json").write_bytes(encoded(designer_config()))
            (work / "input-bundle.json").write_bytes(encoded(inputs))
            actual = command([executable, "run", "--standalone", "--archived", "--agent", "case-designer",
                              "--format", "json", "--model", "gateway/target", "--file", str(work / "input-bundle.json"),
                              "Design the seven input-only cases requested in your instructions. Return JSON only."],
                             work, child, folder, redactor, 180, 2)
            design = accept_design(actual)
        manifest = freeze(design, inputs, folder / "pack")
        metadata = {"status": "GENERATED_AND_FROZEN", "opencode_version": VERSION,
                    "model": env["LLM_MODEL"], "tool_calls": 0, "mcp_configured": False,
                    "workspace": "temporary directory outside repository",
                    "input_files": ["input-bundle.json"], "input_sha256": digest(encoded(inputs)),
                    "manifest_sha256": digest(encoded(manifest)), "seed": args.seed,
                    "scope": "No SUT execution or observed outputs used. Requirements baseline still needs stakeholder review."}
        (folder / "generation.json").write_bytes(encoded(metadata))
        print(f"Generated and froze 7 cases: {folder / 'pack'}")
        return 0
    except (OSError, ValueError, TypeError, KeyError, subprocess.SubprocessError) as exc:
        (folder / "error.json").write_bytes(encoded({"status": "ERROR", "error": redactor.text(str(exc))}))
        print(redactor.text(str(exc)), file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
