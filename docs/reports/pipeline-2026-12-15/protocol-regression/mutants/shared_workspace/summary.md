# MCP protocol regression (Python client)

- Status: **FAIL**; exit code: **1**
- Cases: 1; PASS 0; FAIL 1; ERROR 0; SKIPPED 0
- Duration: 0.233s; MCP Python client; no LLM

| Case | Category | Required | Result | Detail |
| :--- | :--- | :--- | :--- | :--- |
| MCP_SPEC_003 | automation | True | FAIL | stop after failed prerequisite: call 5 file_read output; exact tool order and count; call 5 file_read output |

## Failure diagnostics

[Full failure details](failure-details.json)

```json
[
  {
    "id": "MCP_SPEC_003",
    "error": "stop after failed prerequisite: call 5 file_read output; exact tool order and count; call 5 file_read output",
    "error_category": "mcp",
    "duration_seconds": 0.135,
    "model_steps": null,
    "failed_assertions": [
      {
        "name": "stop after failed prerequisite: call 5 file_read output",
        "passed": false,
        "expected": {
          "content": "alpha-payload-113"
        },
        "actual": {
          "content": "beta-payload-427",
          "size": 16,
          "sha256": "a8d87730abeb6c9ebf84e60bc0b1490695130b1c574392ddc8a9b78ebc9b4492",
          "is_binary": 0,
          "storage_class": "vfs"
        },
        "error_category": "mcp"
      },
      {
        "name": "exact tool order and count",
        "passed": false,
        "expected": [
          "workspace_create",
          "workspace_create",
          "file_write",
          "file_write",
          "file_read",
          "file_read"
        ],
        "actual": [
          "workspace_create",
          "workspace_create",
          "file_write",
          "file_write",
          "file_read"
        ],
        "error_category": "runner"
      },
      {
        "name": "call 5 file_read output",
        "passed": false,
        "expected": {
          "content": "alpha-payload-113"
        },
        "actual": {
          "content": "beta-payload-427",
          "size": 16,
          "sha256": "a8d87730abeb6c9ebf84e60bc0b1490695130b1c574392ddc8a9b78ebc9b4492",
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
          "name": "spec-MCP_SPEC_003-20261215T033633Z-ad53855b"
        }
      },
      {
        "tool": "workspace_create",
        "arguments": {
          "name": "spec-MCP_SPEC_003-20261215T033633Z-ad53855b-b"
        }
      },
      {
        "tool": "file_write",
        "arguments": {
          "content": "alpha-payload-113",
          "path": "spec/shared-name.txt",
          "session_id": "385aa7d11bf04041b3708ffde2d8a57d"
        }
      },
      {
        "tool": "file_write",
        "arguments": {
          "content": "beta-payload-427",
          "path": "spec/shared-name.txt",
          "session_id": "fef0122ad1aa484aa33182de2b339cbe"
        }
      },
      {
        "tool": "file_read",
        "arguments": {
          "path": "spec/shared-name.txt",
          "session_id": "385aa7d11bf04041b3708ffde2d8a57d"
        }
      }
    ]
  }
]
```

Assertions compare actual MCP protocol responses against immutable scenarios.
Skipped optional cases are not coverage. Automated acceptance supports, and does not replace, UAT.
Details: [JSON](report.json), [JUnit](junit.xml), [requirement traceability](traceability.md).
