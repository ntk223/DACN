# Requirement → testcase → evidence

Traceability for MCP suites; a passing selected case is not proof of complete requirement coverage. Auth remains conditional until enabled on a real auth target.

| Requirement | Result in this run | Observed cases |
| :--- | :--- | :--- |
| REQ-CONNECTION | NOT_EXECUTED | Not executed in this suite |
| REQ-VFS | PASS_SELECTED | [MCP_SPEC_001](MCP_SPEC_001/events.jsonl): PASS, [MCP_SPEC_002](MCP_SPEC_002/events.jsonl): PASS |
| REQ-LIFECYCLE | NOT_EXECUTED | Not executed in this suite |
| REQ-SYNC | PASS_SELECTED | [MCP_SPEC_005](MCP_SPEC_005/events.jsonl): PASS |
| REQ-ISOLATION | PASS_SELECTED | [MCP_SPEC_003](MCP_SPEC_003/events.jsonl): PASS |
| REQ-PATH | PASS_SELECTED | [MCP_SPEC_004](MCP_SPEC_004/events.jsonl): PASS |
| REQ-EXIT | PASS_SELECTED | [MCP_SPEC_006](MCP_SPEC_006/events.jsonl): PASS |
| REQ-TIMEOUT | PASS_SELECTED | [MCP_SPEC_007](MCP_SPEC_007/events.jsonl): PASS |
| REQ-CONFLICT | NOT_EXECUTED | Not executed in this suite |
| REQ-AUTH | NOT_EXECUTED | Not executed in this suite |
