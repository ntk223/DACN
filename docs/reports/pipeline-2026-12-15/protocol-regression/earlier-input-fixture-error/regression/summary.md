# MCP protocol regression (Python client)

- Status: **FAIL**; exit code: **1**
- Cases: 14; PASS 13; FAIL 1; ERROR 0; SKIPPED 0
- Duration: 31.743s; MCP Python client; no LLM

| Case | Category | Required | Result | Detail |
| :--- | :--- | :--- | :--- | :--- |
| MCP_INT_001 | integration | True | PASS |  |
| MCP_INT_002 | integration | True | PASS |  |
| MCP_AUTO_001 | automation | True | PASS |  |
| MCP_AUTO_002 | automation | True | PASS |  |
| MCP_AUTO_003 | automation | True | PASS |  |
| MCP_AUTO_004 | automation | True | PASS |  |
| MCP_AUTO_005 | automation | True | PASS |  |
| MCP_AUTO_006 | automation | True | PASS |  |
| MCP_AUTO_007 | automation | True | PASS |  |
| MCP_AUTO_008 | automation | True | PASS |  |
| MCP_AUTO_009 | automation | True | PASS |  |
| MCP_AUTO_010 | automation | True | PASS |  |
| MCP_AUTO_011 | automation | True | PASS |  |
| MCP_ACC_001 | acceptance | True | FAIL | stop after failed prerequisite: call 2 file_write arguments; stop after failed prerequisite: call 2 file_write execution; exact tool order and count; call 2 file_write arguments; call 2 file_write execution |

## Failure diagnostics

[Full failure details](failure-details.json)

```json
[
  {
    "id": "MCP_ACC_001",
    "error": "stop after failed prerequisite: call 2 file_write arguments; stop after failed prerequisite: call 2 file_write execution; exact tool order and count; call 2 file_write arguments; call 2 file_write execution",
    "error_category": "agent",
    "duration_seconds": 0.054,
    "model_steps": null,
    "failed_assertions": [
      {
        "name": "stop after failed prerequisite: call 2 file_write arguments",
        "passed": false,
        "expected": {
          "session_id": "65c6c06af1074f1db68a91ad73e1c678",
          "path": "input.json",
          "content": {
            "$json": {
              "run_id": "20261215T033252Z-de7961ff",
              "numbers": [
                1,
                2,
                3,
                4,
                5,
                6,
                7,
                8,
                9,
                10
              ]
            }
          }
        },
        "actual": {
          "session_id": "65c6c06af1074f1db68a91ad73e1c678",
          "path": "input.json",
          "content": {
            "$json": {
              "run_id": "20261215T033252Z-de7961ff",
              "numbers": [
                1,
                2,
                3,
                4,
                5,
                6,
                7,
                8,
                9,
                10
              ]
            }
          }
        },
        "error_category": "agent"
      },
      {
        "name": "stop after failed prerequisite: call 2 file_write execution",
        "passed": false,
        "expected": "successful tool result",
        "actual": {
          "error": {
            "message": "Error executing tool file_write: 1 validation error for file_writeArguments\ncontent\n  Input should be a valid string [type=string_type, input_value={'$json': {'run_id': '202... 4, 5, 6, 7, 8, 9, 10]}}, input_type=dict]\n    For further information visit https://errors.pydantic.dev/2.12/v/string_type"
          }
        },
        "error_category": "mcp"
      },
      {
        "name": "exact tool order and count",
        "passed": false,
        "expected": [
          "workspace_create",
          "file_write",
          "file_write",
          "sandbox_start",
          "command_run",
          "sync_pull",
          "file_read",
          "file_edit",
          "command_run",
          "sync_pull",
          "file_read",
          "sandbox_stop",
          "sandbox_status",
          "file_read"
        ],
        "actual": [
          "workspace_create",
          "file_write"
        ],
        "error_category": "runner"
      },
      {
        "name": "call 2 file_write arguments",
        "passed": false,
        "expected": {
          "session_id": "65c6c06af1074f1db68a91ad73e1c678",
          "path": "input.json",
          "content": {
            "$json": {
              "run_id": "20261215T033252Z-de7961ff",
              "numbers": [
                1,
                2,
                3,
                4,
                5,
                6,
                7,
                8,
                9,
                10
              ]
            }
          }
        },
        "actual": {
          "session_id": "65c6c06af1074f1db68a91ad73e1c678",
          "path": "input.json",
          "content": {
            "$json": {
              "run_id": "20261215T033252Z-de7961ff",
              "numbers": [
                1,
                2,
                3,
                4,
                5,
                6,
                7,
                8,
                9,
                10
              ]
            }
          }
        },
        "error_category": "runner"
      },
      {
        "name": "call 2 file_write execution",
        "passed": false,
        "expected": "successful tool result",
        "actual": {
          "error": {
            "message": "Error executing tool file_write: 1 validation error for file_writeArguments\ncontent\n  Input should be a valid string [type=string_type, input_value={'$json': {'run_id': '202... 4, 5, 6, 7, 8, 9, 10]}}, input_type=dict]\n    For further information visit https://errors.pydantic.dev/2.12/v/string_type"
          }
        },
        "error_category": "mcp"
      }
    ],
    "tool_calls": [
      {
        "tool": "workspace_create",
        "arguments": {
          "name": "mcp-MCP_ACC_001-20261215T033252Z-de7961ff"
        }
      },
      {
        "tool": "file_write",
        "arguments": {
          "session_id": "65c6c06af1074f1db68a91ad73e1c678",
          "path": "input.json",
          "content": {
            "$json": {
              "run_id": "20261215T033252Z-de7961ff",
              "numbers": [
                1,
                2,
                3,
                4,
                5,
                6,
                7,
                8,
                9,
                10
              ]
            }
          }
        }
      }
    ]
  }
]
```

Assertions compare actual MCP protocol responses against immutable scenarios.
Skipped optional cases are not coverage. Automated acceptance supports, and does not replace, UAT.
Details: [JSON](report.json), [JUnit](junit.xml), [requirement traceability](traceability.md).
