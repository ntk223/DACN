# Requirement → testcase → evidence

Traceability for MCP suites; a passing selected case is not proof of complete requirement coverage. Auth remains conditional until enabled on a real auth target.

| Requirement | Result in this run | Observed cases |
| :--- | :--- | :--- |
| REQ-CONNECTION | PASS_SELECTED | [MCP_INT_001](MCP_INT_001/events.jsonl): PASS, [MCP_INT_002](MCP_INT_002/events.jsonl): PASS |
| REQ-VFS | PASS_SELECTED | [MCP_AUTO_001](MCP_AUTO_001/events.jsonl): PASS, [MCP_GOAL_001](MCP_GOAL_001/events.jsonl): PASS |
| REQ-LIFECYCLE | FAIL | [MCP_AUTO_005](MCP_AUTO_005/events.jsonl): PASS, [MCP_ACC_001](MCP_ACC_001/events.jsonl): PASS, [MCP_GOAL_002](MCP_GOAL_002/events.jsonl): FAIL |
| REQ-SYNC | FAIL | [MCP_AUTO_008](MCP_AUTO_008/events.jsonl): FAIL, [MCP_ACC_001](MCP_ACC_001/events.jsonl): PASS, [MCP_GOAL_002](MCP_GOAL_002/events.jsonl): FAIL |
| REQ-ISOLATION | PASS_SELECTED | [MCP_AUTO_009](MCP_AUTO_009/events.jsonl): PASS, [MCP_GOAL_003](MCP_GOAL_003/events.jsonl): PASS |
| REQ-PATH | FAIL | [MCP_AUTO_002](MCP_AUTO_002/events.jsonl): FAIL, [MCP_AUTO_003](MCP_AUTO_003/events.jsonl): PASS, [MCP_AUTO_004](MCP_AUTO_004/events.jsonl): PASS |
| REQ-EXIT | PASS_SELECTED | [MCP_AUTO_006](MCP_AUTO_006/events.jsonl): PASS |
| REQ-TIMEOUT | PASS_SELECTED | [MCP_AUTO_007](MCP_AUTO_007/events.jsonl): PASS |
| REQ-CONFLICT | FAIL | [MCP_AUTO_010](MCP_AUTO_010/events.jsonl): FAIL, [MCP_AUTO_011](MCP_AUTO_011/events.jsonl): PASS |
| REQ-AUTH | SKIPPED | MCP_INT_003: SKIPPED |
