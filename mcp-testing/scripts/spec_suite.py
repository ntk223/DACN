"""Compile and freeze input-only black-box designs; never learn expectations from the SUT."""
from __future__ import annotations

import argparse
import hashlib
import json
import shlex
from datetime import UTC, datetime
from pathlib import Path

import jsonschema

MODULE = Path(__file__).resolve().parents[1]
SPEC = MODULE / "spec"
PROPERTIES = {"roundtrip": "REQ-VFS", "isolation": "REQ-ISOLATION", "rejected_write": "REQ-PATH",
              "linearity": "REQ-SYNC", "exit_status": "REQ-EXIT", "timeout": "REQ-TIMEOUT"}
PACK_FILES = {"input-bundle.json", "design.json", "integration.json", "automation.json", "acceptance.json"}


def digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def encoded(value) -> bytes:
    return (json.dumps(value, ensure_ascii=False, sort_keys=True, indent=2) + "\n").encode()


def design_schema() -> dict:
    text = {"type": "string", "minLength": 1, "maxLength": 240}
    path = {"type": "string", "pattern": r"^spec/[a-z][a-z0-9_-]{0,30}\.txt$"}
    content = {"type": "string", "maxLength": 500, "pattern": r"^[^\u0000]*$"}
    definitions = {
        "roundtrip": {"path": path, "content": content},
        "isolation": {"path": path, "first": content, "second": content},
        "rejected_write": {"path": path, "content": content, "probe": {"enum": ["../outside.txt", "spec/../../outside.txt"]}},
        "linearity": {"numbers": {"type": "array", "minItems": 3, "maxItems": 8,
                                   "items": {"type": "integer", "minimum": -50, "maximum": 50}},
                      "multiplier": {"type": "integer", "minimum": -5, "maximum": 5, "not": {"enum": [0, 1]}}},
        "exit_status": {"code": {"type": "integer", "minimum": 1, "maximum": 31},
                        "marker": {"type": "string", "pattern": "^[a-z][a-z0-9_-]{2,30}$"}},
        "timeout": {"marker": {"type": "string", "pattern": "^[a-z][a-z0-9_-]{2,30}$"}},
    }
    variants = [{"type": "object", "additionalProperties": False,
                 "required": ["id", "property", "requirement_id", "inputs", "rationale"],
                 "properties": {"id": {"type": "string", "pattern": "^MCP_SPEC_[0-9]{3}$"},
                     "property": {"const": prop}, "requirement_id": {"const": PROPERTIES[prop]},
                     "inputs": {"type": "object", "additionalProperties": False,
                                "required": list(fields), "properties": fields}, "rationale": text}}
                for prop, fields in definitions.items()]
    return {"type": "object", "additionalProperties": False, "required": ["version", "cases"],
            "properties": {"version": {"const": 1}, "cases": {"type": "array", "minItems": 7,
                           "maxItems": 7, "items": {"oneOf": variants}}}}


def bundle(seed: int) -> dict:
    return {"requirements": json.loads((SPEC / "requirements.json").read_text()),
            "contract": json.loads((SPEC / "contract.json").read_text()),
            "design_schema": design_schema(), "diversity_seed": seed}


def validate_design(design: dict, inputs: dict) -> None:
    # The locally defined schema is authoritative, not one supplied by the model.
    try:
        jsonschema.validate(design, design_schema())
    except jsonschema.ValidationError as exc:
        raise ValueError("Input-only design schema rejected: " + exc.message) from exc
    cases = design["cases"]
    if len({c["id"] for c in cases}) != 7:
        raise ValueError("Duplicate design IDs")
    counts = {prop: sum(c["property"] == prop for c in cases) for prop in PROPERTIES}
    if counts != {prop: 2 if prop == "roundtrip" else 1 for prop in PROPERTIES}:
        raise ValueError("All six properties are required, plus empty and Unicode roundtrips")
    contents = [c["inputs"]["content"] for c in cases if c["property"] == "roundtrip"]
    if "" not in contents or not any("\n" in t and any(ord(ch) > 127 for ch in t) for t in contents):
        raise ValueError("Empty and Unicode/newline boundaries must both be covered")
    required_ids = {r["id"] for r in inputs["requirements"]["requirements"]}
    for case in cases:
        if case["requirement_id"] not in required_ids:
            raise ValueError("Unknown requirement")
        data = case["inputs"]
        if any("{{" in str(v) or "}}" in str(v) for v in data.values()):
            raise ValueError("Template injection in synthetic data")
        if case["property"] == "isolation" and (not data["first"] or data["first"] == data["second"]):
            raise ValueError("Isolation payloads must be nonempty and different")
        if case["property"] == "linearity":
            ns = data["numbers"]
            if not sum(ns) or not any(n < 0 for n in ns) or not any(n > 0 for n in ns):
                raise ValueError("Linearity requires a nonzero sum and mixed signs")


def call(name: str, args: dict, output: dict | None = None, **extra) -> dict:
    value = {"name": name, "arguments": args, **extra}
    if output is not None:
        value["expected_output"] = output
    return value


def compile_design(design: dict, inputs: dict) -> list[dict]:
    validate_design(design, inputs)
    cases = []
    for item in design["cases"]:
        prop, data = item["property"], item["inputs"]
        calls, steps = [], []

        def add(name, args, output=None, *, calls=calls, steps=steps, **extra):
            calls.append(call(name, args, output, **extra))
            # Expected outputs never enter the execution task.
            task_args = json.dumps(args, ensure_ascii=False).replace("{{sid}}", "<sid>").replace("{{sid_b}}", "<sid_b>")
            steps.append(f"{len(steps)+1}. Call {name} with arguments {task_args}.")

        def create(var="sid", suffix="", steps=steps):
            add("workspace_create", {"name": "spec-{{test_id}}-{{run_id}}" + suffix},
                capture={var: "session_id"}, optional_arguments={"conflict_policy": "sandbox_wins"})
            steps[-1] += f" Remember the returned session_id as <{var}> for later steps."

        def args(**values):
            return {"session_id": "{{sid}}", **values}

        def start():
            add("sandbox_start", args(ttl_seconds=600), {"state": "RUNNING"})

        def stop():
            add("sandbox_stop", args(), {"state": "STANDBY"}, optional_arguments={"force": False})

        def command(code, stdout=None, *, exit_code=0, stderr="", timeout=30, timed_out=False):
            output = {"timed_out": timed_out}
            if exit_code is not None:
                output["exit_code"] = exit_code
            if stdout is not None:
                output["stdout"] = stdout
            if stderr is not None:
                output["stderr"] = stderr
            add("command_run", args(command=code, timeout_seconds=timeout), output,
                optional_arguments={"cwd": {"$in": ["", "."]}, "env": {"$in": [None, {}]}})

        def python(code):
            return "python -c " + shlex.quote(code)

        create()
        if prop == "roundtrip":
            add("file_write", args(path=data["path"], content=data["content"]))
            add("file_read", args(path=data["path"]), {"content": data["content"]})
        elif prop == "isolation":
            create("sid_b", "-b")
            add("file_write", args(path=data["path"], content=data["first"]))
            add("file_write", {"session_id": "{{sid_b}}", "path": data["path"], "content": data["second"]})
            add("file_read", args(path=data["path"]), {"content": data["first"]})
            add("file_read", {"session_id": "{{sid_b}}", "path": data["path"]}, {"content": data["second"]})
        elif prop == "rejected_write":
            add("file_write", args(path=data["path"], content=data["content"]))
            add("file_write", args(path=data["probe"], content="invalid write"),
                expected_error={"code": inputs["contract"]["path_error_code"]})
            add("file_read", args(path=data["path"]), {"content": data["content"]})
        elif prop == "linearity":
            # Workload uses a loop; oracle is a mathematical sum, independent of SUT output.
            program = (f"VALUES = {data['numbers']!r}\nMULTIPLIER = 1\n"
                       "total = 0\nfor value in VALUES:\n    total += value\n"
                       "from pathlib import Path\nanswer = total * MULTIPLIER\n"
                       "Path('spec/result.txt').write_text(str(answer) + '\\n')\nprint(answer)\n")
            add("file_write", args(path="spec/main.py", content=program))
            start()
            command("python spec/main.py", str(sum(data["numbers"])) + "\n")
            add("file_edit", args(path="spec/main.py", old_text="MULTIPLIER = 1",
                                  new_text=f"MULTIPLIER = {data['multiplier']}"))
            answer = str(sum(data["numbers"]) * data["multiplier"]) + "\n"
            command("python spec/main.py", answer)
            add("sync_pull", args(), {"pulled": True, "failures": []})
            stop()
            add("file_read", args(path="spec/result.txt"), {"content": answer})
        elif prop == "exit_status":
            start()
            command(python(f"import sys; sys.stderr.write({(data['marker'] + chr(10))!r}); sys.exit({data['code']})"),
                    "", exit_code=data["code"], stderr=data["marker"] + "\n")
            command(python("print('still-running')"), "still-running\n")
            stop()
        elif prop == "timeout":
            start()
            child = "import time; from pathlib import Path; time.sleep(4); Path('late.txt').write_text('leaked')"
            parent = f"import subprocess,sys,time; subprocess.Popen([sys.executable,'-c',{child!r}]); time.sleep(10)"
            command(python(parent), None, exit_code=None, stderr=None, timeout=1, timed_out=True)
            check = ("import time; from pathlib import Path; time.sleep(5); "
                     f"assert not Path('late.txt').exists(), 'child survived timeout'; print({data['marker']!r})")
            command(python(check), data["marker"] + "\n", timeout=10)
            stop()
        prompt = ("Execute these numbered steps sequentially. Create only the workspace(s) listed. "
                  "Use returned session IDs for the placeholder variables. Do not invent results, add calls, "
                  "retry, change file content or change the commands. A rejected_write error, nonzero exit "
                  "or command timeout is intentional: record it and continue the remaining listed steps.\n" + "\n".join(steps))
        cases.append({"id": item["id"], "category": "automation", "description": prop + ": " + item["rationale"],
                      "prompt": prompt, "expected_tool_calls": calls, "timeout_seconds": 300,
                      "max_llm_steps": min(30, len(calls) + 5), "severity": "high", "required": True,
                      "setup": {"mode": "agent", "data": "synthetic private workspace(s)"},
                      "cleanup": {"mode": "stop_owned_sandbox"},
                      "provenance": {"requirement_id": item["requirement_id"], "property": prop,
                                     "oracle": "specification compiler; no observed outputs"}})
    return cases


def freeze(design: dict, inputs: dict, folder: Path) -> dict:
    cases = compile_design(design, inputs)
    folder.mkdir(parents=True, exist_ok=False)
    values = {"design.json": design, "input-bundle.json": inputs,
              "automation.json": cases, "integration.json": [], "acceptance.json": []}
    for name, value in values.items():
        (folder / name).write_bytes(encoded(value))
    manifest = {"version": 1, "frozen_at": datetime.now(UTC).isoformat(),
                "compiler_sha256": digest(Path(__file__).read_bytes()),
                "designer_prompt_sha256": digest((SPEC / "designer.md").read_bytes()),
                "files": {name: digest((folder / name).read_bytes()) for name in sorted(PACK_FILES)},
                "review_status": inputs["requirements"]["review_status"],
                "scope": "Frozen before SUT execution; integrity hash is not a human approval signature."}
    (folder / "manifest.json").write_bytes(encoded(manifest))
    return manifest


def verify_pack(folder: Path) -> dict:
    if not folder.is_dir() or {p.name for p in folder.iterdir()} != PACK_FILES | {"manifest.json"}:
        raise ValueError("Frozen pack file inventory is invalid")
    if any(p.is_symlink() for p in folder.iterdir()):
        raise ValueError("Symlinks are not allowed in frozen packs")
    manifest = json.loads((folder / "manifest.json").read_text())
    actual = {name: digest((folder / name).read_bytes()) for name in sorted(PACK_FILES)}
    if manifest.get("files") != actual or manifest.get("compiler_sha256") != digest(Path(__file__).read_bytes()):
        raise ValueError("Frozen pack/compiler changed; review and freeze a new version before execution")
    if manifest.get("designer_prompt_sha256") != digest((SPEC / "designer.md").read_bytes()):
        raise ValueError("Designer prompt changed")
    inputs = json.loads((folder / "input-bundle.json").read_text())
    if inputs != bundle(inputs["diversity_seed"]):
        raise ValueError("Requirement/contract/schema baseline changed")
    design = json.loads((folder / "design.json").read_text())
    expected = {"automation.json": compile_design(design, inputs), "integration.json": [], "acceptance.json": []}
    for name, value in expected.items():
        if json.loads((folder / name).read_text()) != value:
            raise ValueError("Expected results do not match the specification compiler")
    return manifest


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["check", "freeze"])
    parser.add_argument("--pack", type=Path, required=True)
    parser.add_argument("--design", type=Path)
    parser.add_argument("--seed", type=int, default=20261210)
    args = parser.parse_args(argv)
    if args.action == "freeze":
        if not args.design:
            parser.error("freeze requires --design")
        freeze(json.loads(args.design.read_text()), bundle(args.seed), args.pack)
    verify_pack(args.pack)
    print("PASS: frozen specification pack verified")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
