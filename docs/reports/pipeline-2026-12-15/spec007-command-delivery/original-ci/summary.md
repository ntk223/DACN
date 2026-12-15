# OpenCode MCP testing

- Status: **FAIL**; exit code: **1**
- Cases: 7; PASS 6; FAIL 1; ERROR 0; SKIPPED 0
- Duration: 213.88s; model: `zai-org/GLM-5.3-Flash`

| Case | Category | Required | Result | Detail |
| :--- | :--- | :--- | :--- | :--- |
| MCP_SPEC_001 | automation | True | PASS |  |
| MCP_SPEC_002 | automation | True | PASS |  |
| MCP_SPEC_003 | automation | True | PASS |  |
| MCP_SPEC_004 | automation | True | PASS |  |
| MCP_SPEC_005 | automation | True | PASS |  |
| MCP_SPEC_006 | automation | True | PASS |  |
| MCP_SPEC_007 | automation | True | FAIL | call 3 command_run arguments; call 3 command_run output |

## Failure diagnostics

[Full failure details](failure-details.json)

```json
[
  {
    "id": "MCP_SPEC_007",
    "error": "call 3 command_run arguments; call 3 command_run output",
    "error_category": "agent",
    "duration_seconds": 86.379,
    "model_steps": 6,
    "failed_assertions": [
      {
        "name": "call 3 command_run arguments",
        "passed": false,
        "expected": {
          "command": "python -c 'import subprocess,sys,time; subprocess.Popen([sys.executable,'\"'\"'-c'\"'\"',\"import time; from pathlib import Path; time.sleep(4); Path('\"'\"'late.txt'\"'\"').write_text('\"'\"'leaked'\"'\"')\"]); time.sleep(10)'",
          "session_id": "e0dbc8d5d94b4a1cbd7be0a5ee1f45f9",
          "timeout_seconds": 1
        },
        "actual": {
          "command": "python -c 'import subprocess,sys,time; subprocess.Popen([sys.executable,'\"'\"'-c'\"'\"',\"import time; from pathlib import Path; time.sleep(4); Path('\\\"'\\\"'late.txt'\\\"'\\\"').write_text('\\\"'\\\"'leaked'\\\"'\\\"')\"]); time.sleep(10)'",
          "session_id": "e0dbc8d5d94b4a1cbd7be0a5ee1f45f9",
          "timeout_seconds": 1
        },
        "error_category": "agent"
      },
      {
        "name": "call 3 command_run output",
        "passed": false,
        "expected": {
          "timed_out": true
        },
        "actual": {
          "exit_code": 1,
          "timed_out": false,
          "duration_ms": 13,
          "stdout": "",
          "stderr": "  File \"<string>\", line 1\n    import subprocess,sys,time; subprocess.Popen([sys.executable,'-c',\"import time; from pathlib import Path; time.sleep(4); Path(\"\\\"late.txt\\\"\").write_text(\"\\\"leaked\\\"\")\"]); time.sleep(10)\n                                                                                                                                    ^\nSyntaxError: unexpected character after line continuation character\n",
          "stdout_bytes": 0,
          "stderr_bytes": 418,
          "truncated": false,
          "sandbox_id": "skc-ed689d7721",
          "sync": {
            "pushed": false,
            "skipped": true,
            "revision": 0,
            "put": 0,
            "deleted": 0
          },
          "policy": {
            "warnings": [],
            "modes": {
              "layer1": "enforce",
              "layer2": "audit"
            }
          }
        },
        "error_category": "mcp"
      }
    ],
    "tool_calls": [
      {
        "tool": "sandbox_workspace_create",
        "arguments": {
          "name": "spec-MCP_SPEC_007-20261215T033151Z-c10ef280"
        }
      },
      {
        "tool": "sandbox_sandbox_start",
        "arguments": {
          "session_id": "e0dbc8d5d94b4a1cbd7be0a5ee1f45f9",
          "ttl_seconds": 600
        }
      },
      {
        "tool": "sandbox_command_run",
        "arguments": {
          "command": "python -c 'import subprocess,sys,time; subprocess.Popen([sys.executable,'\"'\"'-c'\"'\"',\"import time; from pathlib import Path; time.sleep(4); Path('\\\"'\\\"'late.txt'\\\"'\\\"').write_text('\\\"'\\\"'leaked'\\\"'\\\"')\"]); time.sleep(10)'",
          "session_id": "e0dbc8d5d94b4a1cbd7be0a5ee1f45f9",
          "timeout_seconds": 1
        }
      },
      {
        "tool": "sandbox_command_run",
        "arguments": {
          "command": "python -c 'import time; from pathlib import Path; time.sleep(5); assert not Path('\"'\"'late.txt'\"'\"').exists(), '\"'\"'child survived timeout'\"'\"'; print('\"'\"'timeout-probe-delta'\"'\"')'",
          "session_id": "e0dbc8d5d94b4a1cbd7be0a5ee1f45f9",
          "timeout_seconds": 10
        }
      },
      {
        "tool": "sandbox_sandbox_stop",
        "arguments": {
          "session_id": "e0dbc8d5d94b4a1cbd7be0a5ee1f45f9"
        }
      }
    ]
  }
]
```

Assertions compare actual OpenCode tool events against immutable scenarios.
Skipped optional cases are not coverage. Automated acceptance supports, and does not replace, UAT.
Details: [JSON](report.json), [JUnit](junit.xml), [requirement traceability](traceability.md).
