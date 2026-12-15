"""Business oracles over real native MCP observations; equivalent valid plans may differ."""
from __future__ import annotations

import json
import posixpath
import shlex

from validate_results import matches, resolve

TOOLS = {"workspace_create", "file_write", "file_read", "file_edit", "file_list", "sandbox_status",
         "sandbox_start", "sandbox_stop", "sync_pull", "command_run"}
GOALS = {"file_update", "program_persistence", "workspace_isolation"}


def check_definition(case):
    if case.get("goal") not in GOALS or not isinstance(case.get("allowed_tools"), list):
        raise ValueError("Unknown goal or missing tool allowlist")
    if not case["allowed_tools"] or set(case["allowed_tools"]) - TOOLS:
        raise ValueError("Unsafe goal tool allowlist")
    if case.get("expected_tool_calls") != [] or not isinstance(case.get("oracle"), dict):
        raise ValueError("Goal cases use independent business oracles, not scripted tool calls")
    if not {"workspace_create", "file_read", "file_write"} <= set(case["allowed_tools"]):
        raise ValueError("Goal needs observable workspace/file operations")
    oracle = case["oracle"]
    fields = {"file_update": {"name", "path", "initial", "final"},
              "program_persistence": {"name", "input_path", "program_path", "result_path", "input", "initial", "final"},
              "workspace_isolation": {"names", "path", "first", "second", "updated"}}
    if set(oracle) != fields[case["goal"]]:
        raise ValueError("Incomplete business oracle")
    resolve(oracle, {"run_id": "probe", "test_id": case["id"]})


def json_equal(text, expected):
    try:
        value = json.loads(text)
        return matches(value, expected) and matches(expected, value)
    except (ValueError, TypeError):
        return False


def python_script(command, path):
    try:
        args = shlex.split(command)
        return (len(args) in {2, 3} and posixpath.basename(args[0]) in {"python", "python3"}
                and (len(args) == 2 or args[1] == "-u") and posixpath.normpath(args[-1]) == path)
    except (ValueError, TypeError):
        return False


def readonly_inspection(command, paths):
    """Recognize a small read-only grammar; shell writes/expansion are never accepted."""
    if not isinstance(command, str) or any(c in command for c in "\n\r$`\\"):
        return False
    try:
        tokens = list(shlex.shlex(command, posix=True, punctuation_chars=True))
    except ValueError:
        return False
    groups = [[]]
    for token in tokens:
        if token == "&&":
            groups.append([])
        else:
            groups[-1].append(token)
    for args in groups:
        if not args:
            return False
        if args == ["pwd"]:
            continue
        if args[0] == "ls" and all(a in {"-l", "-a", "-la", "-al", "."} for a in args[1:]):
            continue
        if args[0] == "cat" and len(args) > 1 and all(a in paths or a in {"./" + p for p in paths} for a in args[1:]):
            continue
        return False
    return True


def validate_goal(case, evidence, initial):
    check_definition(case)
    oracle = resolve(case["oracle"], initial)
    calls, assertions = evidence["calls"], []

    def check(name, passed, expected, actual, category="agent"):
        assertions.append({"name": name, "passed": bool(passed), "expected": expected, "actual": actual,
                           "error_category": None if passed else category})

    creates = [(i, c) for i, c in enumerate(calls) if c["tool"] == "sandbox_workspace_create"]
    names = oracle.get("names", [oracle.get("name")])
    owned = {}
    for i, call in creates:
        name = call["arguments"].get("name")
        sid, wid = call["result"].get("session_id"), call["result"].get("workspace_id")
        if name in names and isinstance(sid, str) and sid and isinstance(wid, str) and wid:
            owned[name] = (i, sid, wid)
    valid = (len(creates) == len(names) == len(owned) and len({v[1] for v in owned.values()}) == len(names)
             and len({v[2] for v in owned.values()}) == len(names))
    check("owned workspace identities", valid, names, list(owned))
    allowed = {"sandbox_" + t for t in case["allowed_tools"]}
    check("permitted tools and bounded plan", bool(calls) and len(calls) <= 40 and all(c["tool"] in allowed for c in calls),
          sorted(allowed), [c["tool"] for c in calls])
    owner_index = {v[1]: v[0] for v in owned.values()}
    scoped = all(c["tool"] == "sandbox_workspace_create" or
                 (c["arguments"].get("session_id") in owner_index and owner_index[c["arguments"]["session_id"]] < i)
                 for i, c in enumerate(calls))
    check("all operations scoped to observed owned sessions", scoped, "owned session after its creation", scoped)
    successful = all(c["status"] == "completed" and "error" not in c["result"] and not c["result"].get("error_detail") for c in calls)
    check("no unexpected tool errors", successful, "all calls successful", successful, "mcp")
    if not valid:
        return assertions

    def reads(sid, path, value):
        return [i for i, c in enumerate(calls) if c["tool"] == "sandbox_file_read" and
                c["arguments"].get("session_id") == sid and posixpath.normpath(c["arguments"].get("path", "")) == path and
                json_equal(c["result"].get("content"), value)]

    def writes(sid, path, value=None):
        return [i for i, c in enumerate(calls) if c["tool"] in {"sandbox_file_write", "sandbox_file_edit"} and
                c["arguments"].get("session_id") == sid and posixpath.normpath(c["arguments"].get("path", "")) == path and
                (value is None or (c["tool"] == "sandbox_file_write" and json_equal(c["arguments"].get("content"), value)))]

    if case["goal"] == "file_update":
        sid = owned[oracle["name"]][1]
        before, after = reads(sid, oracle["path"], oracle["initial"]), reads(sid, oracle["path"], oracle["final"])
        original, changed = writes(sid, oracle["path"], oracle["initial"]), writes(sid, oracle["path"])
        holds = any(w < r < edit < final for w in original for r in before for edit in changed for final in after)
        check("file initial and updated JSON observed in causal order", holds,
              {"initial": oracle["initial"], "final": oracle["final"]}, {"initial_reads": before, "final_reads": after}, "mcp")
    elif case["goal"] == "workspace_isolation":
        a, b = [owned[name][1] for name in names]
        ai, bi = reads(a, oracle["path"], oracle["first"]), reads(b, oracle["path"], oracle["second"])
        af, bf = reads(a, oracle["path"], oracle["updated"]), reads(b, oracle["path"], oracle["second"])
        wa, wb = writes(a, oracle["path"], oracle["first"]), writes(b, oracle["path"], oracle["second"])
        updates = writes(a, oracle["path"])
        holds = any(x < ra < edit < fa and y < rb < edit < fb for x in wa for y in wb
                    for ra in ai for rb in bi for edit in updates for fa in af for fb in bf)
        check("both workspaces read correctly before and after updating A", holds,
              {"A": oracle["updated"], "B": oracle["second"]}, {"A_initial": ai, "B_reads": bi, "A_final": af}, "mcp")
    else:
        sid = owned[oracle["name"]][1]
        starts = [(i, c) for i, c in enumerate(calls) if c["tool"] == "sandbox_sandbox_start" and c["result"].get("state") == "RUNNING"]
        stops = [i for i, c in enumerate(calls) if c["tool"] == "sandbox_sandbox_stop" and
                 c["result"].get("state") == "STANDBY" and not c["arguments"].get("force")]
        check("one sandbox started and stopped without force", len(starts) == len(stops) == 1, "one start/stop", [len(starts), len(stops)])
        commands = [(i, c) for i, c in enumerate(calls) if c["tool"] == "sandbox_command_run"]
        program_commands = [(i, c) for i, c in commands if python_script(c["arguments"].get("command"), oracle["program_path"])]
        paths = {oracle[k] for k in ["input_path", "program_path", "result_path"]}
        check("commands run the requested Python file", bool(program_commands) and all(
            python_script(c["arguments"].get("command"), oracle["program_path"]) or
            readonly_inspection(c["arguments"].get("command"), paths) for _, c in commands),
            "run the requested Python file; optional read-only pwd/ls/cat inspection", [c["arguments"].get("command") for _, c in commands])
        outputs = {k: [i for i, c in program_commands if c["result"].get("exit_code") == 0 and
                       c["result"].get("timed_out") is False and json_equal(c["result"].get("stdout"), oracle[k])]
                   for k in ["initial", "final"]}
        inputs = writes(sid, oracle["input_path"], oracle["input"])
        edits = writes(sid, oracle["program_path"])
        result_writes = writes(sid, oracle["result_path"])
        pull = [i for i, c in enumerate(calls) if c["tool"] == "sandbox_sync_pull" and
                c["result"].get("pulled") is True and c["result"].get("failures") == []]
        after = reads(sid, oracle["result_path"], oracle["final"])
        holds = any(start < first and w < first < edit < last < p < stop < read
                    and any(program_write < first for program_write in edits)
                    for w in inputs for start, _ in starts for first in outputs["initial"] for edit in edits
                    for last in outputs["final"] for p in pull for stop in stops for read in after)
        check("program outcomes, auto-sync and persisted result", holds, oracle["final"],
              {"command_outputs": outputs, "post_stop_reads": after}, "mcp")
        no_result_write = not result_writes
        check("program result not forged by file tools", no_result_write, "command-generated result", result_writes)
        check("input data remains unchanged", all(i in inputs for i in writes(sid, oracle["input_path"])), True,
              writes(sid, oracle["input_path"]))
        if starts:
            sb = starts[0][1]["result"].get("sandbox_id")
            check("commands use observed sandbox", bool(sb) and all(c["result"].get("sandbox_id") == sb for _, c in commands), sb,
                  [c["result"].get("sandbox_id") for _, c in commands])
    return assertions
