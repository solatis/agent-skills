# agent-skills

Skills in the [Agent Skills](https://agentskills.io) format, for Claude Code,
Codex and Google Antigravity.

| Skill       | Use                                                 | Needs                                        |
| ----------- | --------------------------------------------------- | -------------------------------------------- |
| `browser`   | inspect web pages in headless Chrome                | Node, Chrome                                 |
| `buildkite` | ensure, watch and read Buildkite builds             | `BUILDKITE_API_TOKEN`, curl, Python 3        |
| `codex`     | a second opinion from OpenAI's codex                | `codex` CLI, Python 3                        |
| `gemini`    | a second opinion from Gemini                        | `agy` CLI, Python 3, the `codex` skill       |
| `consensus` | several models answer, attack and distil one result | the `codex` and `gemini` skills; Claude Code |
| `shortcut`  | read, create and move Shortcut stories              | Node, Python 3, a configured Shortcut CLI    |

## Install

```bash
npx skills add solatis/agent-skills -g -s '*' \
  -a claude-code codex antigravity antigravity-cli -y
```

This puts one copy in `~/.agents/skills/` and symlinks the other agents' skill
folders to it. Install `gemini` and `consensus` together with the skills they
need: they look for them in the folder next to their own.

## Update

Edit a skill here, commit and push, then:

```bash
npx skills update -g
```
