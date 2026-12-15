# OpenCode MCP testing

- Status: **ERROR**; exit code: **2**
- Cases: 4; PASS 1; FAIL 0; ERROR 0; SKIPPED 3
- Duration: 6.626s; model: `zai-org/GLM-5.3-Flash`

| Case | Category | Required | Result | Detail |
| :--- | :--- | :--- | :--- | :--- |
| MCP_AUTO_002 | automation | True | PASS |  |
| MCP_AUTO_008 | automation | True | SKIPPED | Not executed: Unbound scenario variable: sid |
| MCP_AUTO_010 | automation | True | SKIPPED | Not executed: Unbound scenario variable: sid |
| MCP_GOAL_002 | acceptance | True | SKIPPED | Not executed: Unbound scenario variable: sid |

Assertions compare actual OpenCode tool events against immutable scenarios.
Skipped optional cases are not coverage. Automated acceptance supports, and does not replace, UAT.
Details: [JSON](report.json), [JUnit](junit.xml), [requirement traceability](traceability.md).

Unbound scenario variable: sid
