# agent-skills

Skills in the [Agent Skills](https://agentskills.io) format, for Claude Code,
Codex and Google Antigravity.

| Skill         | Use                                                 | Needs                                         |
| ------------- | --------------------------------------------------- | --------------------------------------------- |
| `browser`     | inspect web pages in headless Chrome                | Node, Chrome                                  |
| `buildkite`   | ensure, watch and read Buildkite builds             | `BUILDKITE_API_TOKEN`, curl, Python 3         |
| `codex`       | a second opinion from OpenAI's codex                | `codex` CLI, Python 3                         |
| `gemini`      | a second opinion from Gemini                        | `agy` CLI, Python 3                           |
| `claude-code` | a second opinion from Claude                        | `claude` CLI, Python 3                        |
| `consensus`   | several models answer, attack and distil one result | a skill for each coding agent that takes part |
| `shortcut`    | read, create and move Shortcut stories              | Node, Python 3, a configured Shortcut CLI     |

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

## Update

Edit a skill here, commit and push, then:

```bash
npx skills update browser buildkite claude-code codex consensus gemini shortcut -g -y
```

This refreshes every copy. Without the names it also updates skills from other
sources. A skill that is new in this repository needs the install command.
