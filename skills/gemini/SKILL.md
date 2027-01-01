---
name: gemini
description: Gets a second opinion from a Google Gemini model, through Antigravity's agy CLI, on a plan, design, decision, diagnosis or argument, and weighs its answer against the code. Use it whenever the user says "ask gemini", "gemini second opinion", "what does gemini think", "run it past gemini", "check this with gemini", "ask agy" or "ask antigravity", and whenever another skill or step says to consult gemini. Covers the model family and effort to pass, how to run it, and follow-up questions. A request for a second opinion that names no model goes to the codex skill. Not for having gemini write code.
---

# Gemini second opinions

This is the codex skill with another model behind it. The brief, the check of
the findings and the report are the same, and only the codex skill describes
them. It is installed next to this skill: read `../codex/SKILL.md`, relative to
the folder that holds this file, first and follow it with these replacements:

- **Scope and Step 1 (the brief)**: as written there, for Gemini. Name in the
  brief every folder outside `--cd` that Gemini needs, and pass each with
  `--add-dir`.
- **Defaults, Step 2 (run) and Follow-ups**: this file replaces them.
- **Step 3 (check the findings) and Step 4 (report)**: as written there. The
  report starts with `Gemini (<model>, <effort>) on <topic>:`.

When the user wants several models, give each the same brief and run them at
the same time. Do not show one the answer of another. Report where they agree
and where they differ, and check the findings of all: agreement is not proof.

## Defaults

| Setting | Value                     | Why                                   |
| ------- | ------------------------- | ------------------------------------- |
| Model   | `carbon` (newest version) | Google's most capable reasoning model |
| Effort  | `high`                    | the highest level that carbon has     |
| Access  | read-only                 | Gemini reads to verify, never writes  |

Keep these unless the user names another model or effort. `--model` takes a
family, `carbon`, `neon`, `helium` or `hydrogen`, which the script resolves to
the newest version that `agy models` lists, or a full name such as
`gemini-4-neon`. Efforts are `low`, `medium`, `high` and `xhigh`, as far as
the model offers them; the script refuses one it does not. Go higher than
`high` only when the user asks. agy has no fast mode.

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
stops with "cannot write to". Gemini stays read-only either way, because the
script gives it a sandbox of its own.

Before the call, go through every path in the brief. Each file outside `--cd`
needs an `--add-dir` with its folder, also a file in your home folder, such as
a plan, a note or a rule file. Leave `--add-dir` out only when no path lies
outside. codex reads such files without an option, so a command copied from a
codex call lacks it. Without it agy denies the read, because nobody can answer
its permission prompt, and Gemini goes on without the file. The run still
exits with 0, and only the answer may say what is missing.

The output starts with two lines, then Gemini's answer:

```text
model: gemini-4-carbon, effort: high, session: 722199a4-...
answer: ~/.local/state/gemini-ask/runs/<session>/turn-1/answer.md
```

Options:

- `--cd <dir>`: the folder Gemini reads. Pass the repository of the plan; the
  default is the current folder.
- `--add-dir <dir>`: another folder it may read, with everything below it;
  repeat for several. It takes a folder and no file, so pass the smallest
  folder that holds what the brief names.
- `--model <family or name>`, `--effort <level>`: other than the defaults.
- `--image <file>`: attach a diagram or screenshot; repeat for several.
- `--timeout <seconds>`: default 3600.

Web search has no option, because agy cannot turn it off. The script tells
Gemini to search only when the brief asks for it, so ask in the brief when the
question depends on outside facts. Gemini cannot open a given URL: paste the
text of a page that matters.

Run it in the background with a timeout of over an hour, wait for it to
finish, and use the answer only when it exits with 0. Meanwhile, leave the
files under review unchanged. On a failure it exits non-zero with agy's error
message and the log's path, and prints no answer. The run folders are private
and are removed after 30 days without use.

## Follow-ups

To ask more in the same session, pass the session id from the first line:

```bash
<skill-dir>/scripts/ask.py --resume <session> <<'BRIEF'
<the follow-up>
BRIEF
```

The follow-up keeps the session's model and folders. `--effort` and `--image`
may change. When files changed since the first turn, say which and ask Gemini
to read them again. Start a new session when the question changes.

## Calling agy without the script

Use the script. If it cannot run, a direct call must keep what the script
handles:

- agy has no read-only switch. `--mode plan` is only an instruction to the
  model, and without settings agy runs in `auto` mode, which edits files. Pass
  `--sandbox` and `--settings` with the JSON that `permission_settings` in the
  script builds.
- Never pass `--dangerously-skip-permissions`.
- An action that would ask for permission ends the turn with exit code 0,
  status `SUCCESS` and an empty response. The `denied_actions` of the result
  name it. Send a follow-up that tells Gemini to go on without the action.
- `-p` takes the next argument as its prompt. For a brief on stdin, use
  `--input-format stream-json --output-format stream-json` with one line
  `{"event":"user","message":{"content":"<brief>"}}`.
- The model name includes the effort: `--model gemini-4-carbon-high`.
