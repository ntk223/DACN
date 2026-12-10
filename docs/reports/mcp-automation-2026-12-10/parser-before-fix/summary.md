# OpenCode MCP testing

- Status: **FAIL**; exit code: **1**
- Cases: 8; PASS 6; FAIL 1; ERROR 0; SKIPPED 1
- Duration: 194.625s; model: `zai-org/GLM-5.3-Flash`

| Case | Category | Required | Result | Detail |
| :--- | :--- | :--- | :--- | :--- |
| MCP_INT_001 | integration | True | PASS |  |
| MCP_INT_002 | integration | True | FAIL | structured agent output |
| MCP_INT_003 | integration | False | SKIPPED | Optional coverage requires MCP_AUTH_REQUIRED=true |
| MCP_AUTO_001 | automation | True | PASS |  |
| MCP_AUTO_002 | automation | True | PASS |  |
| MCP_AUTO_003 | automation | True | PASS |  |
| MCP_AUTO_004 | automation | True | PASS |  |
| MCP_ACC_001 | acceptance | True | PASS |  |

Assertions compare actual OpenCode tool events against immutable scenarios.
Skipped optional cases are not coverage. Automated acceptance supports, and does not replace, UAT.
Details: [JSON](report.json), [JUnit](junit.xml).
