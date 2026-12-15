# Specification-based backend mutation checks

Status: **PASS**

These are real storage-behavior mutants executed through native OpenCode/MCP, not edited trace fixtures.
A kill requires the same frozen case to PASS on the original gateway and fail only MCP output assertions on the mutant.
Agent/provider failures do not count as kills. This is a targeted three-mutant check, not a global mutation score.

| Mutant | Case | Result |
| :--- | :--- | :--- |
| unicode_loss | MCP_SPEC_002 | KILLED |
| empty_newline | MCP_SPEC_001 | KILLED |
| shared_workspace | MCP_SPEC_003 | KILLED |
