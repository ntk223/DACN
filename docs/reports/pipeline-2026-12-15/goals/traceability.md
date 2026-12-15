# Requirement → testcase → evidence

Traceability for MCP suites; a passing selected case is not proof of complete requirement coverage. Auth remains conditional until enabled on a real auth target.

| Requirement | Result in this run | Observed cases |
| :--- | :--- | :--- |
| REQ-CONNECTION | NOT_EXECUTED | Not executed in this suite |
| REQ-VFS | PASS_SELECTED | [MCP_GOAL_001](MCP_GOAL_001/events.jsonl): PASS |
| REQ-LIFECYCLE | PASS_SELECTED | [MCP_GOAL_002](MCP_GOAL_002/events.jsonl): PASS |
| REQ-SYNC | PASS_SELECTED | [MCP_GOAL_002](MCP_GOAL_002/events.jsonl): PASS |
| REQ-ISOLATION | PASS_SELECTED | [MCP_GOAL_003](MCP_GOAL_003/events.jsonl): PASS |
| REQ-PATH | NOT_EXECUTED | Not executed in this suite |
| REQ-EXIT | NOT_EXECUTED | Not executed in this suite |
| REQ-TIMEOUT | NOT_EXECUTED | Not executed in this suite |
| REQ-CONFLICT | NOT_EXECUTED | Not executed in this suite |
| REQ-AUTH | NOT_EXECUTED | Not executed in this suite |
