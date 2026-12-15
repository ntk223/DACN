# OpenCode MCP testing

- Status: **FAIL**; exit code: **1**
- Cases: 1; PASS 0; FAIL 1; ERROR 0; SKIPPED 0
- Duration: 13.986s; model: `zai-org/GLM-5.3-Flash`

| Case | Category | Required | Result | Detail |
| :--- | :--- | :--- | :--- | :--- |
| MCP_SPEC_001 | automation | True | FAIL | call 3 file_read output |

Assertions compare actual OpenCode tool events against immutable scenarios.
Skipped optional cases are not coverage. Automated acceptance supports, and does not replace, UAT.
Details: [JSON](report.json), [JUnit](junit.xml).
