---
name: codebase-analysis
description: Builds an understanding of a codebase, or of the part of it the user names, and returns a summary of its structure, patterns, flows and decisions. Runs when the user asks for that understanding itself, such as a tour of an unfamiliar repository. A task that only needs to read some code reads it directly.
---

# Codebase analysis

This skill builds an understanding of a codebase, or of the part of it that
the user names. A script prints the workflow one step at a time: scope,
survey, deepen and synthesize. In the survey you start one subagent per focus
area, and each one runs four steps of its own. Each step ends with the command
of the next step, and the last step asks for the summary.

The first step: run this command in the shell, and follow what it prints.
`<skill-dir>` is the absolute path of the folder that holds this SKILL.md.

```bash
python3 "<skill-dir>/scripts/analyze.py" --step 1
```
