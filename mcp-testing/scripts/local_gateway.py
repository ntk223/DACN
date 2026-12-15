"""Deploy/stop the actual project gateway for CI. This is not a proxy or second MCP implementation."""
from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

import docker

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
from agent_ci import prepare, stop_gateway
from demo_e2e import cleanup


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=["start", "stop"])
    parser.add_argument("--output-dir", required=True, type=Path)
    parser.add_argument("--image", default="sandbox-kit/sandbox:w2")
    parser.add_argument("--mutation", choices=["unicode_loss", "empty_newline", "shared_workspace"],
                        help="Test-only backend mutation in a private deployment; never a production flag")
    args = parser.parse_args()
    folder = args.output_dir.resolve()
    if args.mode == "start":
        gateway_command = None
        if args.mutation:
            gateway_command = [sys.executable, str(Path(__file__).with_name("mutation_gateway.py")), args.mutation]
        code = prepare(folder, args.image, "opencode", gateway_command=gateway_command)
        if code == 0:
            state = json.loads((folder / "state.json").read_text())
            values = {"mcp_server_url": state["base_url"] + "/mcp/", "mcp_health_url": state["base_url"] + "/health"}
            (folder / "endpoints.json").write_text(json.dumps(values, indent=2) + "\n")
            if os.environ.get("GITHUB_OUTPUT"):
                with Path(os.environ["GITHUB_OUTPUT"]).open("a") as stream:
                    stream.writelines(f"{key}={value}\n" for key, value in values.items())
            print(json.dumps(values), flush=True)
        return code
    if not (folder / "state.json").exists():
        print("No owned deployment state; nothing to clean")
        return 0
    errors = []
    try:
        stop_gateway(json.loads((folder / "state.json").read_text()))
    except (OSError, RuntimeError) as exc:
        errors.append(str(exc))
    client = None
    try:
        client = docker.from_env(timeout=15)
        cleanup(client, folder / "data")
    except (docker.errors.DockerException, OSError) as exc:
        errors.append(str(exc))
    finally:
        if client is not None:
            client.close()
    (folder / "cleanup.json").write_text(json.dumps({"errors": errors}, indent=2) + "\n")
    print("Gateway cleanup: " + ("FAIL" if errors else "PASS"))
    return 2 if errors else 0


if __name__ == "__main__":
    raise SystemExit(main())
