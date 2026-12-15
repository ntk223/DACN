"""Independent expectations must resist weakened designs, rehashed oracles and false mutation kills."""
from __future__ import annotations

import ast
import json
import shlex
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "mcp-testing/scripts"))
from design_tests import accept_design, designer_config, designer_env
from mutation_campaign import mutation_killed
from mutation_gateway import install_mutation
from run_tests import load_cases, render_task
from spec_suite import SPEC, bundle, digest, encoded, freeze, verify_pack
from validate_results import resolve


@pytest.fixture
def design():
    return json.loads((SPEC / "frozen/design.json").read_text())


def test_committed_pack_has_complete_properties_and_is_loadable():
    manifest = verify_pack(SPEC / "frozen")
    cases, source = load_cases("all", [], SPEC / "frozen")
    assert len(cases) == 7 and all(c["required"] for c in cases)
    assert source["frozen_manifest"] == digest(encoded(manifest))
    assert {c["provenance"]["requirement_id"] for c in cases} == {
        "REQ-VFS", "REQ-ISOLATION", "REQ-PATH", "REQ-SYNC", "REQ-EXIT", "REQ-TIMEOUT"}
    for case in cases:
        resolve(case["prompt"], {"run_id": "probe", "test_id": case["id"]})


def test_timeout_command_delivery_preserves_nested_quotes_without_exposing_expected_outputs():
    cases, _ = load_cases("all", [], SPEC / "frozen")
    case = next(c for c in cases if c["id"] == "MCP_SPEC_007")
    task = render_task(case, {"run_id": "probe", "test_id": case["id"]})
    blocks = [part.split("\n```", 1)[0] for part in task.split("```bash\n")[1:]]
    expected = [c["arguments"]["command"] for c in case["expected_tool_calls"] if c["name"] == "command_run"]
    assert blocks == expected
    # Validate the parent and its nested child as Python source without executing either.
    parent = ast.parse(shlex.split(blocks[0])[2])
    compile(parent, "timeout-parent", "exec")
    child = next(n.args[0].elts[2].value for n in ast.walk(parent)
                 if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute) and n.func.attr == "Popen")
    compile(child, "timeout-child", "exec")
    assert "expected_output" not in task and "timed_out" not in task
    assert "copy" in task.lower() and "do not add backslashes" in task


def test_command_delivery_does_not_add_a_scripted_plan_to_agent_goals():
    cases, _ = load_cases("all", [])
    for case in cases:
        task = render_task(case, {"run_id": "probe", "test_id": case["id"]})
        if case.get("kind") == "goal_acceptance":
            assert task == f"Test ID: {case['id']}\n{case['prompt'].replace('{{run_id}}', 'probe').replace('{{test_id}}', case['id'])}\n"
            assert "Verbatim command inputs" not in task


@pytest.mark.parametrize("attack", ["expected", "command", "missing-property", "duplicate-id", "same-payloads",
                                    "no-empty", "no-unicode", "zero-sum", "template", "bad-requirement", "unsafe-path", "bool-number"])
def test_design_rejects_oracle_injection_and_weak_coverage(design, tmp_path, attack):
    lookup = {c["property"]: c for c in design["cases"]}
    if attack in {"expected", "command"}:
        design["cases"][0][attack] = "model-chosen expected value or arbitrary command"
    elif attack == "missing-property":
        design["cases"].pop()
    elif attack == "duplicate-id":
        design["cases"][1]["id"] = design["cases"][0]["id"]
    elif attack == "same-payloads":
        lookup["isolation"]["inputs"]["second"] = lookup["isolation"]["inputs"]["first"]
    elif attack == "no-empty":
        for case in design["cases"]:
            if case["property"] == "roundtrip" and not case["inputs"]["content"]:
                case["inputs"]["content"] = "not empty"
    elif attack == "no-unicode":
        lookup["roundtrip"]["inputs"]["content"] = "ascii\n"
    elif attack == "zero-sum":
        lookup["linearity"]["inputs"]["numbers"] = [-1, 0, 1]
    elif attack == "template":
        lookup["roundtrip"]["inputs"]["content"] = "{{sid}}"
    elif attack == "bad-requirement":
        lookup["timeout"]["requirement_id"] = "REQ-NOT-IN-BASELINE"
    elif attack == "unsafe-path":
        lookup["roundtrip"]["inputs"]["path"] = "../../host-file.txt"
    elif attack == "bool-number":
        lookup["linearity"]["inputs"]["numbers"][0] = True
    with pytest.raises(ValueError):
        freeze(design, bundle(1), tmp_path / "pack")
    assert not (tmp_path / "pack").exists()


@pytest.mark.parametrize("rehash", [False, True])
def test_frozen_expected_cannot_be_weakened_even_if_file_hash_is_updated(design, tmp_path, rehash):
    pack = tmp_path / "pack"
    freeze(design, bundle(1), pack)
    cases = json.loads((pack / "automation.json").read_text())
    cases[0]["required"] = False
    (pack / "automation.json").write_bytes(encoded(cases))
    if rehash:
        manifest = json.loads((pack / "manifest.json").read_text())
        manifest["files"]["automation.json"] = digest((pack / "automation.json").read_bytes())
        (pack / "manifest.json").write_bytes(encoded(manifest))
    with pytest.raises(ValueError, match="changed|Expected results"):
        verify_pack(pack)


def test_baseline_drift_and_extra_files_fail_closed(design, tmp_path):
    pack = tmp_path / "pack"
    freeze(design, bundle(1), pack)
    (pack / "unreviewed.txt").write_text("extra input")
    with pytest.raises(ValueError, match="inventory"):
        verify_pack(pack)
    (pack / "unreviewed.txt").unlink()
    manifest = json.loads((pack / "manifest.json").read_text())
    manifest["compiler_sha256"] = "different compiler"
    (pack / "manifest.json").write_bytes(encoded(manifest))
    with pytest.raises(ValueError, match="compiler changed"):
        verify_pack(pack)


def test_designer_has_no_mcp_tools_repo_environment_or_sut_results(tmp_path):
    config = designer_config()
    assert "mcp" not in config
    assert config["permissions"] == [{"action": "*", "resource": "*", "effect": "deny"}]
    assert config["agents"]["case-designer"]["permissions"] == config["permissions"]
    env = designer_env({"PATH": "/bin", "LLM_API_KEY": "test-key", "MCP_ACCESS_TOKEN": "private",
                        "MCP_SERVER_URL": "http://private", "PYTHONPATH": "/repo/src", "OPENCODE_CONFIG": "/repo/config"}, tmp_path)
    assert not {"MCP_ACCESS_TOKEN", "MCP_SERVER_URL", "PYTHONPATH", "OPENCODE_CONFIG"} & env.keys()
    inputs = bundle(1)
    assert set(inputs) == {"requirements", "contract", "design_schema", "diversity_seed"}


@pytest.mark.parametrize("bad", ["tools", "provider", "timeout", "unfinished"])
def test_designer_cannot_claim_success_after_tool_use_or_runtime_failure(bad):
    rows = [{"type": "text", "part": {"text": '{"version":1,"cases":[]}'}},
            {"type": "step_finish", "part": {"reason": "stop"}}]
    actual = {"exit_code": 0, "interrupted": None}
    if bad == "tools":
        rows.insert(0, {"type": "tool_use", "part": {"id": "x", "tool": "read",
                        "state": {"status": "completed", "input": {}, "output": "{}"}}})
    elif bad == "provider":
        rows.append({"type": "error", "error": {"message": "provider unavailable"}})
    elif bad == "timeout":
        actual["interrupted"] = "timeout"
    elif bad == "unfinished":
        rows.pop()
    actual["events"] = "\n".join(json.dumps(r) for r in rows)
    with pytest.raises(ValueError):
        accept_design(actual)


@pytest.mark.parametrize("issue", [None, "agent", "provider", "missing-order", "cleanup", "no-failure"])
def test_only_real_mcp_output_failures_count_as_backend_mutant_kills(issue):
    report = {"exit_code": 1, "cases": [{"id": "MCP_SPEC_001", "status": "FAIL", "assertions": [
        {"name": "exact tool order and count", "passed": True},
        {"name": "call 3 file_read output", "passed": False, "error_category": "mcp"}]}]}
    case = report["cases"][0]
    if issue == "agent":
        case["assertions"][-1]["error_category"] = "agent"
    elif issue == "provider":
        report["exit_code"] = 2
    elif issue == "missing-order":
        case["assertions"][0]["passed"] = False
    elif issue == "cleanup":
        case["cleanup_error"] = "cleanup failed"
    elif issue == "no-failure":
        case["assertions"][-1]["passed"] = True
    assert mutation_killed(report, "MCP_SPEC_001") is (issue is None)


@pytest.mark.parametrize("mutant", ["unicode_loss", "empty_newline", "shared_workspace"])
def test_real_storage_mutants_violate_same_input_based_property(design, tmp_path, mutant):
    from sandbox_kit_clone.config import Settings
    from sandbox_kit_clone.vfs.core import VFS
    chosen = next(c for c in design["cases"] if (
        c["property"] == "isolation" if mutant == "shared_workspace" else
        c["property"] == "roundtrip" and bool(c["inputs"]["content"]) == (mutant == "unicode_loss")))
    data = chosen["inputs"]

    def property_holds(folder):
        settings = Settings(data_dir=folder)
        stores = [VFS(folder / "a.sqlite", settings)]
        try:
            if mutant == "shared_workspace":
                stores.append(VFS(folder / "b.sqlite", settings))
                stores[0].write_file(data["path"], data["first"])
                stores[1].write_file(data["path"], data["second"])
                return stores[0].read_file(data["path"]).decode() == data["first"]
            stores[0].write_file(data["path"], data["content"])
            return stores[0].read_file(data["path"]).decode() == data["content"]
        finally:
            for store in stores:
                store.close()

    assert property_holds(tmp_path / "control")
    undo = install_mutation(mutant)
    try:
        assert not property_holds(tmp_path / "mutant")
    finally:
        undo()
