# OpenCode MCP testing

- Status: **FAIL**; exit code: **1**
- Cases: 3; PASS 2; FAIL 1; ERROR 0; SKIPPED 0
- Duration: 91.786s; model: `zai-org/GLM-5.3-Flash`

| Case | Category | Required | Result | Detail |
| :--- | :--- | :--- | :--- | :--- |
| MCP_GOAL_001 | acceptance | True | PASS |  |
| MCP_GOAL_002 | acceptance | True | PASS |  |
| MCP_GOAL_003 | acceptance | True | FAIL | owned workspace identities; all operations scoped to observed owned sessions |

Assertions compare actual OpenCode tool events against immutable scenarios.
Skipped optional cases are not coverage. Automated acceptance supports, and does not replace, UAT.
Details: [JSON](report.json), [JUnit](junit.xml), [requirement traceability](traceability.md).
