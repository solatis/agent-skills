# agent-skills

Skills in the [Agent Skills](https://agentskills.io) format, for Claude Code,
Codex and Google Antigravity.

| Skill               | Use                                                 | Needs                                         |
| ------------------- | --------------------------------------------------- | --------------------------------------------- |
| `browser`           | inspect web pages in headless Chrome                | Node, Chrome                                  |
| `buildkite`         | ensure, watch and read Buildkite builds             | `BUILDKITE_API_TOKEN`, curl, Python 3         |
| `codex`             | a second opinion from OpenAI's codex                | `codex` CLI, Python 3                         |
| `gemini`            | a second opinion from Gemini                        | `agy` CLI, Python 3                           |
| `claude-code`       | a second opinion from Claude                        | `claude` CLI, Python 3                        |
| `consensus`         | several models answer, attack and distil one result | a skill for each coding agent that takes part |
| `shortcut`          | read, create and move Shortcut stories              | Node, Python 3, a configured Shortcut CLI     |
| `deepthink`         | structured reasoning for open-ended questions       | Python 3.10                                   |
| `problem-analysis`  | find the root cause of a problem                    | Python 3.10                                   |
| `prompt-engineer`   | optimize or design prompts                          | Python 3.10                                   |
| `codebase-analysis` | build an understanding of a codebase                | Python 3                                      |

## Install

```bash
npx skills add solatis/agent-skills -g \
  -a claude-code codex antigravity antigravity-cli -y --copy
```

`--copy` gives each agent its own files. With symlinks, Antigravity finds the
skills but its terminal sandbox blocks their scripts. Edit the skills in this
repository and never in an installed copy, which an update overwrites.

No skill refers to another by name. `consensus` asks the coding agents that you
name, through whatever skill is installed for each. `codex`, `gemini` and
`claude-code` start a subagent when the agent that runs them is the one they
ask.

`deepthink`, `problem-analysis`, `prompt-engineer` and `codebase-analysis` are
workflows that a script prints one step at a time. Each skill uses only the
standard library and the files in its own directory, so a copy of that directory
works anywhere. `codebase-analysis` explores on a small model of Claude Code or
Codex, which `EXPLORER_MODELS` in its script names, unless you name another.
`prompt-engineer/papers/` holds the papers behind its references, as Markdown in
plain git.

After a change to one of these four, run their tests:

```bash
python3 -m unittest discover -s tests
```

## Update

Edit a skill here, commit and push, then:

```bash
npx skills update browser buildkite claude-code codebase-analysis codex consensus \
  deepthink gemini problem-analysis prompt-engineer shortcut -g -y
```

This refreshes every copy. Without the names it also updates skills from other
sources. A skill that is new in this repository needs the install command.
