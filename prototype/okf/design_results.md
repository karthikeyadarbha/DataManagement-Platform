# Test: should documents be converted to OKF clause files before MCP serves them?

Run 2026-12-20. Pass marks were set before the first run.

| Pass mark | Result |
| --- | --- |
| 1. All four documents split automatically, no piece over 300 words | **Fail** |
| 2. A new version flags exactly the rules whose paragraph changed | **Pass**, comparing by wording |
| 3. The right paragraph reaches the model in 10 of 12 questions, 3 more than today | **Pass**, almost all from questions by number |
| 4. Each document converts in under a minute with no hand fixes | **Fail** for the CDE register |

**Conclusion.** The gains come from giving each clause an identity and comparing versions by
wording. None needed OKF: the agent test used plain pieces, not the OKF files. Keep OKF as an
export for when another team or tool needs it.

Answers that were usable, out of 12 (one person's reading, not scored by the script):

| Model | Today | With clause pieces and `get_clause` |
| --- | --- | --- |
| llama3.1:8b | 4 | 8 (three times it had the text and still did not answer) |
| qwen2:7b | 6 (five confident wrong answers when asked by number) | 11 |

Not tested: permissions, a SharePoint connection, a real new version (the changes were made
up), scale, several teams reading the same files, and the steward's effort.

Details: [documents](design_results_documents.md), [agent](design_results_agent.md).
