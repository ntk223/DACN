# Requirement → testcase → evidence

Traceability for MCP suites; a passing selected case is not proof of complete requirement coverage. Auth remains conditional until enabled on a real auth target.

| Requirement | Result in this run | Observed cases |
| :--- | :--- | :--- |
| REQ-CONNECTION | NOT_EXECUTED | Not executed in this suite |
| REQ-VFS | NOT_EXECUTED | Not executed in this suite |
| REQ-LIFECYCLE | SKIPPED | MCP_GOAL_002: SKIPPED |
| REQ-SYNC | SKIPPED | MCP_AUTO_008: SKIPPED, MCP_GOAL_002: SKIPPED |
| REQ-ISOLATION | NOT_EXECUTED | Not executed in this suite |
| REQ-PATH | PASS_SELECTED | [MCP_AUTO_002](MCP_AUTO_002/events.jsonl): PASS |
| REQ-EXIT | NOT_EXECUTED | Not executed in this suite |
| REQ-TIMEOUT | NOT_EXECUTED | Not executed in this suite |
| REQ-CONFLICT | SKIPPED | MCP_AUTO_010: SKIPPED |
| REQ-AUTH | NOT_EXECUTED | Not executed in this suite |
