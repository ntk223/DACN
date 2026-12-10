# OpenCode MCP testing

- Status: **FAIL**; exit code: **1**
- Cases: 15; PASS 13; FAIL 1; ERROR 0; SKIPPED 1
- Duration: 1149.436s; model: `zai-org/GLM-5.3-Flash`

| Case | Category | Required | Result | Detail |
| :--- | :--- | :--- | :--- | :--- |
| MCP_INT_001 | integration | True | PASS |  |
| MCP_INT_002 | integration | True | PASS |  |
| MCP_INT_003 | integration | False | SKIPPED | Optional coverage requires MCP_AUTH_REQUIRED=true |
| MCP_AUTO_001 | automation | True | PASS |  |
| MCP_AUTO_002 | automation | True | PASS |  |
| MCP_AUTO_003 | automation | True | PASS |  |
| MCP_AUTO_004 | automation | True | PASS |  |
| MCP_AUTO_005 | automation | True | FAIL | exact tool order and count; call 14 sandbox_status arguments; call 14 sandbox_status output |
| MCP_AUTO_006 | automation | True | PASS |  |
| MCP_AUTO_007 | automation | True | PASS |  |
| MCP_AUTO_008 | automation | True | PASS |  |
| MCP_AUTO_009 | automation | True | PASS |  |
| MCP_AUTO_010 | automation | True | PASS |  |
| MCP_AUTO_011 | automation | True | PASS |  |
| MCP_ACC_001 | acceptance | True | PASS |  |

Assertions compare actual OpenCode tool events against immutable scenarios.
Skipped optional cases are not coverage. Automated acceptance supports, and does not replace, UAT.
Details: [JSON](report.json), [JUnit](junit.xml).
