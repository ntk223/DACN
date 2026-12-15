# MCP protocol regression (Python client)

- Status: **FAIL**; exit code: **1**
- Cases: 1; PASS 0; FAIL 1; ERROR 0; SKIPPED 0
- Duration: 0.191s; MCP Python client; no LLM

| Case | Category | Required | Result | Detail |
| :--- | :--- | :--- | :--- | :--- |
| MCP_SPEC_001 | automation | True | FAIL | stop after failed prerequisite: call 3 file_read output; call 3 file_read output |

## Failure diagnostics

[Full failure details](failure-details.json)

```json
[
  {
    "id": "MCP_SPEC_001",
    "error": "stop after failed prerequisite: call 3 file_read output; call 3 file_read output",
    "error_category": "mcp",
    "duration_seconds": 0.092,
    "model_steps": null,
    "failed_assertions": [
      {
        "name": "stop after failed prerequisite: call 3 file_read output",
        "passed": false,
        "expected": {
          "content": ""
        },
        "actual": {
          "content": "\n",
          "size": 1,
          "sha256": "01ba4719c80b6fe911b091a7c05124b64eeece964e09c058ef8f9805daca546b",
          "is_binary": 0,
          "storage_class": "vfs"
        },
        "error_category": "mcp"
      },
      {
        "name": "call 3 file_read output",
        "passed": false,
        "expected": {
          "content": ""
        },
        "actual": {
          "content": "\n",
          "size": 1,
          "sha256": "01ba4719c80b6fe911b091a7c05124b64eeece964e09c058ef8f9805daca546b",
          "is_binary": 0,
          "storage_class": "vfs"
        },
        "error_category": "mcp"
      }
    ],
    "tool_calls": [
      {
        "tool": "workspace_create",
        "arguments": {
          "name": "spec-MCP_SPEC_001-20261215T033629Z-d3ac4cee"
        }
      },
      {
        "tool": "file_write",
        "arguments": {
          "content": "",
          "path": "spec/empty-note.txt",
          "session_id": "b1ec8874ab24490aa7450400222440f5"
        }
      },
      {
        "tool": "file_read",
        "arguments": {
          "path": "spec/empty-note.txt",
          "session_id": "b1ec8874ab24490aa7450400222440f5"
        }
      }
    ]
  }
]
```

Assertions compare actual MCP protocol responses against immutable scenarios.
Skipped optional cases are not coverage. Automated acceptance supports, and does not replace, UAT.
Details: [JSON](report.json), [JUnit](junit.xml), [requirement traceability](traceability.md).
