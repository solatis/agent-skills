---
name: claude-code
description: Gets a second opinion from an Anthropic Claude model, through the Claude Code CLI, on a plan, design, decision, diagnosis or argument, and weighs its answer against the code. For use from Codex, Antigravity (agy) and other agents that are not Claude themselves. Use it whenever the user says "ask claude", "ask claude code", "claude second opinion", "what does claude think", "run it past claude" or "check this with claude", and whenever another skill or step says to consult claude. Covers the model family and effort to pass, how to run it, and follow-up questions. A request for a second opinion that names no model goes to the codex skill. Not for having claude write code, and not for questions about how Claude Code works.
---

# Claude second opinions

This is the codex skill with another model behind it. The brief, the check of
the findings and the report are the same, and only the codex skill describes
them. It is installed next to this skill: read `../codex/SKILL.md`, relative to
the folder that holds this file, first and follow it with these replacements:

- **Scope and Step 1 (the brief)**: as written there, for Claude. Name in the
  brief every folder outside `--cd` that Claude needs, and pass each with
  `--add-dir`.
- **Defaults, Step 2 (run) and Follow-ups**: this file replaces them.
- **Step 3 (check the findings) and Step 4 (report)**: as written there. The
  report starts with `Claude (<model>, <effort>) on <topic>:`.

If you are Claude yourself, this gives you your own model with a fresh context
and not another model's view. Say so to the user, and use it only when they
still want it.

When the user wants several models, give each the same brief and run them at
the same time. Do not show one the answer of another. Report where they agree
and where they differ, and check the findings of all: agreement is not proof.

## Defaults

| Setting | Value                   | Why                                  |
| ------- | ----------------------- | ------------------------------------ |
| Model   | `opus` (newest version) | strong reasoning for complex plans   |
| Effort  | `high`                  | plans need depth; cost is accepted   |
| Access  | read-only               | Claude reads to verify, never writes |

Keep these unless the user names another model or effort. `--model` takes a
family, `opus`, `sonnet`, `haiku` or `fable`, which Claude Code resolves to its
newest version, or a full name such as `claude-opus-5-6`. Efforts are `low`,
`medium`, `high`, `xhigh` and `max`. Go higher than `high`, or to `fable`, which
costs more, only when the user asks.

## Run it

Pass the brief on stdin; the script prints the answer. `<skill-dir>` is the
absolute path of the folder that holds this file, not that of the codex skill:

```bash
<skill-dir>/scripts/ask.py --cd <repo> \
  --add-dir <folder outside the repo> <<'BRIEF'
<the brief>
BRIEF
```

**Run it outside your own sandbox.** Where your commands run in one, ask for
this in the first call: `sandbox_permissions: "require_escalated"` in Codex,
`BypassSandbox: true` in agy. Inside, the script cannot write its run folder and
stops with "cannot write to", and Claude Code cannot save the session. Claude
stays read-only either way, because the script gives it a sandbox of its own.

Before the call, go through every path in the brief. Each file outside `--cd`
needs an `--add-dir` with its folder, also a file in your home folder, such as
a plan, a note or a rule file. Leave `--add-dir` out only when no path lies
outside. Without it Claude's file tools are refused, and it goes on without the
file. The run still exits with 0, and only the answer may say what is missing.

The output starts with two lines, then Claude's answer:

```text
model: claude-opus-5-6, effort: high, session: 681c4bf1-...
answer: ~/.local/state/claude-ask/runs/<session>/turn-1/answer.md
```

Options:

- `--cd <dir>`: the folder Claude reads. Pass the repository of the plan; the
  default is the current folder.
- `--add-dir <dir>`: another folder it may read, with everything below it;
  repeat for several. It takes a folder and no file, so pass the smallest
  folder that holds what the brief names.
- `--model <family or name>`, `--effort <level>`: other than the defaults.
- `--search`: web search, when the question depends on outside facts.
- `--image <file>`: attach a diagram or screenshot; repeat for several.
- `--timeout <seconds>`: default 3600.

Claude gets none of the user's settings, global instructions, skills, hooks or
MCP servers. What it must know of the user's preferences goes in the brief.

Run it in the background with a timeout of over an hour, wait for it to
finish, and use the answer only when it exits with 0. Meanwhile, leave the
files under review unchanged. On a failure it exits non-zero with Claude Code's
error message and the log's path, and prints no answer. The run folders are
private and are removed after 30 days without use.

## Follow-ups

To ask more in the same session, pass the session id from the first line:

```bash
<skill-dir>/scripts/ask.py --resume <session> <<'BRIEF'
<the follow-up>
BRIEF
```

The follow-up keeps the session's model, folders and search setting. `--effort`
and `--image` may change. When files changed since the first turn, say which and
ask Claude to read them again. Start a new session when the question changes.

## Calling claude without the script

Use the script. If it cannot run, a direct call must keep what the script
handles:

- `claude --print --restricted --strict-mcp-config --disable-slash-commands`,
  with the brief on stdin and the repository as the current folder.
- `--tools Read,Grep,Glob,Bash --allowedTools Bash --permission-mode dontAsk`.
  Leave out the tools that write. With `dontAsk` nothing waits for an answer.
- `--settings` with the JSON that `sandbox_settings` in the script builds.
  Without it, `--allowedTools Bash` lets Claude change files. Do not deny writes
  to `/` as a whole: every command then exits with 1.
- Never pass `--dangerously-skip-permissions`. `--bare` fails with a
  subscription login, because it reads only an API key.
- `--restricted` does not load the repository's `AGENTS.md`. Tell Claude in the
  prompt to read it.
- On `--resume <session>`, every other option is passed again.
