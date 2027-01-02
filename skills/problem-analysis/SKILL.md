---
name: problem-analysis
description: Invoke IMMEDIATELY via python script when user requests problem analysis or root cause investigation. Do NOT explore first - the script orchestrates the investigation.
---

# Problem Analysis

Root cause identification skill. Identifies WHY a problem occurs, NOT how to fix
it.

## Invocation

`<skill-dir>` is the absolute path of the folder that holds this SKILL.md.

<invoke working-dir="<skill-dir>" cmd="python3 scripts/analyze.py --step 1" />

Do NOT explore or analyze first. Run the script and follow its output.
