# Requirement → testcase → evidence

Traceability for MCP suites; a passing selected case is not proof of complete requirement coverage. Auth remains conditional until enabled on a real auth target.

| Requirement | Result in this run | Observed cases |
| :--- | :--- | :--- |
| REQ-CONNECTION | NOT_EXECUTED | Not executed in this suite |
| REQ-VFS | NOT_EXECUTED | Not executed in this suite |
| REQ-LIFECYCLE | NOT_EXECUTED | Not executed in this suite |
| REQ-SYNC | NOT_EXECUTED | Not executed in this suite |
| REQ-ISOLATION | PASS_SELECTED | [MCP_AUTO_009](MCP_AUTO_009/protocol.jsonl): PASS |
| REQ-PATH | NOT_EXECUTED | Not executed in this suite |
| REQ-EXIT | NOT_EXECUTED | Not executed in this suite |
| REQ-TIMEOUT | NOT_EXECUTED | Not executed in this suite |
| REQ-CONFLICT | NOT_EXECUTED | Not executed in this suite |
| REQ-AUTH | NOT_EXECUTED | Not executed in this suite |
