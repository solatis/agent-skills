---
name: deepthink
description: Invoke IMMEDIATELY via python script when user requests structured reasoning for open-ended analytical questions. Do NOT explore first - the script orchestrates the thinking workflow.
---

# DeepThink

When this skill activates, IMMEDIATELY invoke the script. The script IS the workflow.

`<skill-dir>` is the absolute path of the folder that holds this SKILL.md.

Invoke:

<invoke working-dir="<skill-dir>" cmd="python3 scripts/think.py --step 1" />

Do NOT explore or analyze first. Run the script and follow its output.
