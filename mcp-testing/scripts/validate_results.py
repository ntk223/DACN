"""Assertions over native OpenCode 2.4.5 CLI events; no MCP client or proxy server."""
from __future__ import annotations

import json
import re
from datetime import datetime, timedelta
from typing import Any

import jsonschema


class EvidenceError(ValueError):
    """Missing, malformed or unsupported CLI evidence must never produce PASS."""


def resolve(value: Any, bindings: dict) -> Any:
    if isinstance(value, dict):
        return {key: resolve(item, bindings) for key, item in value.items()}
    if isinstance(value, list):
        return [resolve(item, bindings) for item in value]
    if isinstance(value, str):
        def replace(match):
            if match[1] not in bindings:
                raise EvidenceError(f"Unbound scenario variable: {match[1]}")
            return str(bindings[match[1]])
        return re.sub(r"\{\{([a-zA-Z_][a-zA-Z_0-9]*)\}\}", replace, value)
    return value


def field(value: Any, path: str) -> Any:
    for name in path.split("."):
        if not isinstance(value, dict) or name not in value:
            raise EvidenceError(f"Missing field: {path}")
        value = value[name]
    return value


def matches(actual: Any, expected: Any) -> bool:
    if isinstance(expected, dict):
        if set(expected) == {"$datetime_delta"}:
            # Renew must extend the observed expiry by the requested duration,
            # rather than merely return another timestamp or a model's claim.
            spec = expected["$datetime_delta"]
            if not isinstance(actual, str) or not isinstance(spec, dict) or set(spec) != {"from", "seconds"}:
                return False
            if not isinstance(spec["from"], str) or type(spec["seconds"]) is not int or spec["seconds"] <= 0:
                return False
            try:
                before, after = datetime.fromisoformat(spec["from"]), datetime.fromisoformat(actual)
                return (before.utcoffset() is not None and after.utcoffset() is not None
                        and after - before == timedelta(seconds=spec["seconds"]))
            except (ValueError, TypeError, OverflowError):
                return False
        if set(expected) == {"$contains"}:
            return isinstance(actual, str) and expected["$contains"] in actual
        if set(expected) == {"$regex"}:
            return isinstance(actual, str) and re.search(expected["$regex"], actual) is not None
        if set(expected) == {"$json"}:
            try:
                return matches(json.loads(actual), expected["$json"])
            except (ValueError, TypeError):
                return False
        if set(expected) == {"$in"}:
            return any(matches(actual, item) for item in expected["$in"])
        return isinstance(actual, dict) and all(key in actual and matches(actual[key], value)
                                               for key, value in expected.items())
    # bool is an int subclass in Python; do not let True satisfy an expected 1.
    return type(actual) is type(expected) and actual == expected


def parse_events(text: str) -> dict:
    calls, texts, errors, steps, seen = [], [], [], 0, {}
    finishes = []
    for number, line in enumerate(text.splitlines(), 1):
        if not line.strip():
            continue
        try:
            event = json.loads(line)
        except ValueError as exc:
            raise EvidenceError(f"Malformed event JSON at line {number}") from exc
        if not isinstance(event, dict):
            raise EvidenceError("CLI event is not an object")
        kind, part = event.get("type"), event.get("part", {})
        if kind == "error":
            errors.append(event.get("error", event))
        elif kind == "step_start":
            steps += 1
        elif kind == "step_finish":
            finishes.append(part.get("reason"))
        elif kind == "text":
            texts.append(part.get("text", ""))
        elif kind == "tool_use":
            state = part.get("state", {})
            call_id = part.get("id") or part.get("partID")
            if not call_id or state.get("status") not in {"completed", "error"}:
                raise EvidenceError("Incomplete tool event or unsupported event schema")
            if not isinstance(state.get("input"), dict):
                raise EvidenceError("Tool arguments are not an object")
            raw = state.get("output", state.get("error", ""))
            try:
                result = json.loads(raw) if isinstance(raw, str) else raw
            except ValueError:
                result = {"error": {"message": str(raw)}}
            if not isinstance(result, dict):
                raise EvidenceError("Tool output is not a JSON object")
            record = {"id": call_id, "tool": part.get("tool"), "arguments": state["input"],
                      "result": result, "status": state["status"], "time": state.get("time", {})}
            if call_id in seen:
                if seen[call_id] != record:
                    raise EvidenceError("Conflicting duplicate tool events")
                continue
            seen[call_id] = record
            calls.append(record)
    final = texts[-1].strip() if texts else ""
    fenced = re.findall(r"```(?:json)?\s*(.*?)```", final, re.DOTALL)
    if len(fenced) == 1:
        final = fenced[0].strip()
    try:
        final_json = json.loads(final)
    except ValueError:
        final_json = None
        # Models may prepend commentary to a valid structured report. Accept one
        # complete terminal report object, never synthesize fields from prose.
        decoder, candidates, offset = json.JSONDecoder(), [], 0
        while offset < len(final):
            start = final.find("{", offset)
            if start < 0:
                break
            try:
                candidate, end = decoder.raw_decode(final[start:])
            except ValueError:
                offset = start + 1
                continue
            offset = start + end
            if isinstance(candidate, dict) and {"test_id", "observations", "errors"} <= set(candidate):
                candidates.append((candidate, offset))
        if len(candidates) == 1 and not final[candidates[0][1]:].strip():
            final_json = candidates[0][0]
    return {"calls": calls, "steps": steps, "provider_errors": errors,
            "completed": bool(finishes) and finishes[-1] == "stop",
            "agent_output": final_json}


def validate(case: dict, evidence: dict, initial: dict) -> list[dict]:
    assertions = []

    def check(name, passed, expected, actual, category="agent"):
        assertions.append({"name": name, "passed": bool(passed), "expected": expected,
                           "actual": actual, "error_category": None if passed else category})

    calls = evidence["calls"]
    check("completed model response", evidence["completed"] and not evidence["provider_errors"], True,
          {"completed": evidence["completed"], "provider_errors": evidence["provider_errors"]})
    output = evidence["agent_output"]
    check("structured agent output", isinstance(output, dict) and output.get("test_id") == case["id"]
          and isinstance(output.get("observations"), list) and isinstance(output.get("errors"), list),
          {"test_id": case["id"], "observations": "array", "errors": "array"}, output)
    if case.get("kind") == "goal_acceptance":
        from validate_goals import validate_goal
        return assertions + validate_goal(case, evidence, initial)
    return assertions + validate_tool_calls(case, calls, initial)


def validate_tool_calls(case: dict, calls: list[dict], initial: dict, *, tool_prefix="sandbox_") -> list[dict]:
    """Shared contract oracle over real calls; protocol clients supply their wire tool names.

    This does not create CLI events or claim that an LLM completed a task.
    """
    assertions, bindings = [], dict(initial)
    expected_calls = case["expected_tool_calls"]

    def check(name, passed, expected, actual, category="agent"):
        assertions.append({"name": name, "passed": bool(passed), "expected": expected,
                           "actual": actual, "error_category": None if passed else category})

    check("exact tool order and count", [c["tool"] for c in calls] ==
          [tool_prefix + c["name"] for c in expected_calls],
          [tool_prefix + c["name"] for c in expected_calls], [c["tool"] for c in calls])
    for index, (actual, template) in enumerate(zip(calls, expected_calls)):
        prefix = f"call {index + 1} {template['name']}"
        if actual["tool"] != tool_prefix + template["name"]:
            # A shifted tool call is an agent plan error, not evidence of a bad MCP output.
            check(prefix + " tool identity", False, tool_prefix + template["name"], actual["tool"])
            continue
        try:
            expected = resolve(template, bindings)
            args = actual["arguments"]
            optional = expected.get("optional_arguments", {})
            allowed = set(expected.get("arguments", {})) | set(optional)
            args_ok = matches(args, expected.get("arguments", {})) and set(args) <= allowed and all(
                key not in args or matches(args[key], value) for key, value in optional.items())
            check(prefix + " arguments", args_ok, expected.get("arguments", {}), args)
            result = actual["result"]
            error = expected.get("expected_error")
            if error:
                error_value = result.get("error", {})
                check(prefix + " expected error", matches(error_value, error), error, result, "mcp")
            else:
                ok = actual["status"] == "completed" and "error" not in result and not result.get("error_detail")
                check(prefix + " execution", ok, "successful tool result", result, "mcp")
            if "expected_output" in expected:
                check(prefix + " output", matches(result, expected["expected_output"]),
                      expected["expected_output"], result, "mcp")
            if "output_schema" in expected:
                valid = True
                try:
                    jsonschema.validate(result, expected["output_schema"])
                except jsonschema.ValidationError:
                    valid = False
                check(prefix + " output schema", valid, expected["output_schema"], result, "mcp")
            for name, path in template.get("capture", {}).items():
                value = field(result, path)
                if not isinstance(value, str) or not value:
                    raise EvidenceError(f"Invalid captured ID: {name}")
                bindings[name] = value
        except (EvidenceError, jsonschema.SchemaError) as exc:
            check(prefix + " evidence", False, "complete valid evidence", str(exc))
    return assertions
