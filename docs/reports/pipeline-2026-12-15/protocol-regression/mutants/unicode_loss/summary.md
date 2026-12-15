# MCP protocol regression (Python client)

- Status: **FAIL**; exit code: **1**
- Cases: 1; PASS 0; FAIL 1; ERROR 0; SKIPPED 0
- Duration: 0.198s; MCP Python client; no LLM

| Case | Category | Required | Result | Detail |
| :--- | :--- | :--- | :--- | :--- |
| MCP_SPEC_002 | automation | True | FAIL | stop after failed prerequisite: call 3 file_read output; call 3 file_read output |

## Failure diagnostics

[Full failure details](failure-details.json)

```json
[
  {
    "id": "MCP_SPEC_002",
    "error": "stop after failed prerequisite: call 3 file_read output; call 3 file_read output",
    "error_category": "mcp",
    "duration_seconds": 0.096,
    "model_steps": null,
    "failed_assertions": [
      {
        "name": "stop after failed prerequisite: call 3 file_read output",
        "passed": false,
        "expected": {
          "content": "Café déjà vu — naïve façade\nGrüße, señor Piñata\n"
        },
        "actual": {
          "content": "Caf dj vu  nave faade\nGre, seor Piata\n",
          "size": 38,
          "sha256": "70cd6c498e673336ad69c12c555ee45d832e397b15b30507ce8bf20c575dd3b0",
          "is_binary": 0,
          "storage_class": "vfs"
        },
        "error_category": "mcp"
      },
      {
        "name": "call 3 file_read output",
        "passed": false,
        "expected": {
          "content": "Café déjà vu — naïve façade\nGrüße, señor Piñata\n"
        },
        "actual": {
          "content": "Caf dj vu  nave faade\nGre, seor Piata\n",
          "size": 38,
          "sha256": "70cd6c498e673336ad69c12c555ee45d832e397b15b30507ce8bf20c575dd3b0",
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
          "name": "spec-MCP_SPEC_002-20261215T033625Z-dd7697e3"
        }
      },
      {
        "tool": "file_write",
        "arguments": {
          "content": "Café déjà vu — naïve façade\nGrüße, señor Piñata\n",
          "path": "spec/accents.txt",
          "session_id": "6d46a9c89f794e02b358eaa971899c67"
        }
      },
      {
        "tool": "file_read",
        "arguments": {
          "path": "spec/accents.txt",
          "session_id": "6d46a9c89f794e02b358eaa971899c67"
        }
      }
    ]
  }
]
```

Assertions compare actual MCP protocol responses against immutable scenarios.
Skipped optional cases are not coverage. Automated acceptance supports, and does not replace, UAT.
Details: [JSON](report.json), [JUnit](junit.xml), [requirement traceability](traceability.md).
