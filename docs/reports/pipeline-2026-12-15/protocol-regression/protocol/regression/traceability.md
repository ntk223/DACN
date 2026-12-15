# Requirement → testcase → evidence

Traceability for MCP suites; a passing selected case is not proof of complete requirement coverage. Auth remains conditional until enabled on a real auth target.

| Requirement | Result in this run | Observed cases |
| :--- | :--- | :--- |
| REQ-CONNECTION | PASS_SELECTED | [MCP_INT_001](MCP_INT_001/protocol.jsonl): PASS, [MCP_INT_002](MCP_INT_002/protocol.jsonl): PASS |
| REQ-VFS | PASS_SELECTED | [MCP_AUTO_001](MCP_AUTO_001/protocol.jsonl): PASS |
| REQ-LIFECYCLE | PASS_SELECTED | [MCP_AUTO_005](MCP_AUTO_005/protocol.jsonl): PASS, [MCP_ACC_001](MCP_ACC_001/protocol.jsonl): PASS |
| REQ-SYNC | PASS_SELECTED | [MCP_AUTO_008](MCP_AUTO_008/protocol.jsonl): PASS, [MCP_ACC_001](MCP_ACC_001/protocol.jsonl): PASS |
| REQ-ISOLATION | PASS_SELECTED | [MCP_AUTO_009](MCP_AUTO_009/protocol.jsonl): PASS |
| REQ-PATH | PASS_SELECTED | [MCP_AUTO_002](MCP_AUTO_002/protocol.jsonl): PASS, [MCP_AUTO_003](MCP_AUTO_003/protocol.jsonl): PASS, [MCP_AUTO_004](MCP_AUTO_004/protocol.jsonl): PASS |
| REQ-EXIT | PASS_SELECTED | [MCP_AUTO_006](MCP_AUTO_006/protocol.jsonl): PASS |
| REQ-TIMEOUT | PASS_SELECTED | [MCP_AUTO_007](MCP_AUTO_007/protocol.jsonl): PASS |
| REQ-CONFLICT | PASS_SELECTED | [MCP_AUTO_010](MCP_AUTO_010/protocol.jsonl): PASS, [MCP_AUTO_011](MCP_AUTO_011/protocol.jsonl): PASS |
| REQ-AUTH | NOT_EXECUTED | Not executed in this suite |
