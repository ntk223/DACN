# OpenCode MCP testing

- Status: **ERROR**; exit code: **2**
- Cases: 8; PASS 0; FAIL 0; ERROR 8; SKIPPED 0
- Duration: 0.001s; model: `None`

| Case | Category | Required | Result | Detail |
| :--- | :--- | :--- | :--- | :--- |
| MCP_ACC_001 | acceptance | True | ERROR | Not executed: MCP_ENVIRONMENT must explicitly be local, ci or staging; production is forbidden |
| MCP_AUTO_001 | automation | True | ERROR | Not executed: MCP_ENVIRONMENT must explicitly be local, ci or staging; production is forbidden |
| MCP_AUTO_002 | automation | True | ERROR | Not executed: MCP_ENVIRONMENT must explicitly be local, ci or staging; production is forbidden |
| MCP_AUTO_003 | automation | True | ERROR | Not executed: MCP_ENVIRONMENT must explicitly be local, ci or staging; production is forbidden |
| MCP_AUTO_004 | automation | False | ERROR | Not executed: MCP_ENVIRONMENT must explicitly be local, ci or staging; production is forbidden |
| MCP_INT_001 | integration | True | ERROR | Not executed: MCP_ENVIRONMENT must explicitly be local, ci or staging; production is forbidden |
| MCP_INT_002 | integration | True | ERROR | Not executed: MCP_ENVIRONMENT must explicitly be local, ci or staging; production is forbidden |
| MCP_INT_003 | integration | False | ERROR | Not executed: MCP_ENVIRONMENT must explicitly be local, ci or staging; production is forbidden |

Assertions compare actual OpenCode tool events against immutable scenarios.
Skipped optional cases are not coverage. Automated acceptance supports, and does not replace, UAT.
Details: [JSON](report.json), [JUnit](junit.xml).

MCP_ENVIRONMENT must explicitly be local, ci or staging; production is forbidden
