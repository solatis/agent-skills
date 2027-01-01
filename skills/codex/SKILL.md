---
name: codex
description: Gets a second opinion from OpenAI's codex CLI on a plan, design, decision, diagnosis or argument, and weighs its answer against the code. Use it whenever the user says "ask codex", "codex second opinion", "what does codex think", "run it past codex", "check this with codex", or asks for a second opinion or independent review of a plan or design, since codex is the user's usual second reviewer; and whenever another skill or step says to consult codex. Covers the model family and effort to pass, how to brief codex, how to run it, how to check and report its findings, and follow-up questions. Not for `codex review` or for having codex write code.
---

# Codex second opinions

Codex is a second model with its own reasoning. Its value is a reading that
is not anchored on yours. The user mostly wants it on complex plans and
designs, where the useful answer is nuanced: an assumption that does not
hold, a case the plan misses, a better shape, or a sound reason to keep the
plan as it is. Everything below serves that use.

## Scope

Use codex here to read and reason, not to change things:

- It runs read-only. It reads files and runs read-only commands to check
  claims, and it writes nothing.
- Do not use `codex review`. Its built-in instructions look for defects that
  a diff introduces, while the user wants judgment on plans and designs. A
  diff that needs a second opinion goes through the path below, with a
  brief you write.
- Do not hand codex an implementation task. The user did not ask for codex
  to write code, and two agents editing one tree collide.

## Defaults

| Setting | Value                    | Why                                 |
| ------- | ------------------------ | ----------------------------------- |
| Model   | `astra` (newest version) | strongest model for complex plans   |
| Effort  | `high`                   | plans need depth; cost is accepted  |
| Fast    | always on                | the user prefers speed over cost    |
| Sandbox | read-only                | codex reads to verify, never writes |

Keep these unless the user names another model or effort. `--model` takes a
family, `astra`, `sol`, `terra` or `luna`, which the script resolves to the
newest version codex lists for the account at the moment of the call, or a
full name such as `gpt-6-sol`. Efforts are `low`, `medium`, `high`, `xhigh`,
`max` and `ultra`, as far as the model offers them; the script refuses one
it does not. Go higher than `high` only when the user asks.

## Step 1: Write the brief

Codex has not seen this conversation, the plan or what was ruled out. It
reads the repository's instruction files (`AGENTS.md`) on its own, and
nothing else of the context. The brief is everything else it knows. Fill in
this skeleton; the bracketed parts are yours, the rest stays as written:

```markdown
# Decision

<what must be decided, who acts on the answer, and what outcome would make
the design a success>

# Constraints and criteria

- Settled decisions, each with its reason: <...>
- Invariants that must hold, and failures that are unacceptable: <...>
- Workload, scale and operating assumptions: <...>
- Trade-offs, in priority order: <...>
- Unknowns that could change the decision: <...>
- Alternatives already rejected, each with its reason: <...>

Respect the settled decisions when you propose alternatives, and say where a
settled decision conflicts with a requirement.

# Proposal

<the plan or design, pasted in full>

# Evidence

<the repository, its revision, and absolute paths of the files the proposal
touches; measurements and earlier results. Mark what is observed and what is
assumed.>

Read the listed files and the callers and dependencies they lead to. This is
a read-only review: change nothing.

# Questions

<your own open questions, most important first, each phrased neutrally>

Evaluate the proposal against the criteria above. Give the strongest case
for keeping it. Find concrete counterexamples to its important assumptions.
Compare the strongest feasible alternative under the same criteria.

Report a finding only if it would change the decision, the design or its
correctness. Leave out style, naming and preference.

Before you report a finding, open the line it rests on and confirm that the
failure happens as you describe. Where a read-only command settles a claim,
run it. Report a finding you could not confirm as a plausible risk, with
what would confirm it.

Work in this order: read the files, test each claim of the proposal against
them, look for counterexamples, then compare the alternative. Decide your
recommendation last, and write it first.

# Answer

1. Your recommendation, and the conditions that would change it.
2. Material findings, most consequential first, numbered F1, F2 and so on.
   For each: the claim, the evidence (cite code as `path:line`), the failure
   scenario (input, state, outcome), its consequence, and the smallest
   correction that suffices. Mark which failures you demonstrated and which
   are plausible risks.
3. Important claims that held up, and why.
4. The strongest alternative, its trade-offs, and when it wins.
5. The remaining uncertainty, and the cheapest check that would settle it.
6. What you inspected, and what you could not verify.

If there are no material defects, say so.

Be concise. Do not restate the proposal. Aim for under 1,500 words, and go
longer only where a finding needs the space to show its failure scenario.
```

Give codex the material, not your conclusion. If you write "I think step 3
is wrong, confirm", you get your own opinion back. Your doubts go in as open
questions next to the others, without saying which way you lean. Do include
the reasons behind settled decisions and rejected alternatives: they are
evidence, and a review without them is weaker.

When another skill gives you the finished text, pass that text unchanged in
place of this brief. That skill then also says what happens with the answer,
so leave out steps 3 and 4.

## Step 2: Run it

If you are Codex yourself, use a subagent instead of the script: see the end
of this step.

Pass the brief on stdin; the script prints the answer. `<skill-dir>` is the
absolute path of the folder that holds this file:

```bash
<skill-dir>/scripts/ask.py --cd <repo> <<'BRIEF'
<the brief>
BRIEF
```

**Run it outside your own sandbox.** Where your commands run in one, ask for
this in the first call: `sandbox_permissions: "require_escalated"` in Codex,
`BypassSandbox: true` in agy. Inside, the script cannot write its run folder and
stops with "cannot write to". codex stays read-only either way, because the
script gives it a sandbox of its own.

The output starts with two lines, then codex's answer:

```text
model: gpt-6.3-astra, effort: high, session: 01a279f3-...
answer: ~/.local/state/codex-ask/runs/<session>/turn-1/answer.md
```

Options:

- `--cd <dir>`: the folder codex reads. Pass the repository of the plan;
  the default is the current folder.
- `--model <family or name>`, `--effort <level>`: other than the defaults.
- `--search`: web search, when the question depends on outside facts.
- `--image <file>`: attach a diagram or screenshot; repeat for several.
- `--timeout <seconds>`: default 3600.

The script keeps each session's brief, events, log and answer in a private
folder, `~/.local/state/codex-ask/runs/<session>/`, and removes folders
unused for 30 days. You write no files and clean up nothing. On a failure it
exits non-zero with codex's error message and the log's path, and prints no
answer.

A run at `high` takes minutes. Run it in the background with a timeout of
over an hour, wait for it to finish, and use the answer only when it exits
with 0. Meanwhile, leave the files under review unchanged, or codex reads a
mixture of two versions.

### If you are Codex yourself

Start a subagent, which needs no second process. Take a new one that has not
seen this conversation, never a fork, with the model and effort from the
defaults or from the user where you can choose them. If the user named a model
or effort that the subagent would not get, or if you cannot start subagents, run
the script.

Make a folder with `mktemp -d`, write the brief to `brief.md` in it, and give
the subagent this prompt:

```text
Read <folder>/brief.md completely. It is your whole task.

Write your complete answer to <folder>/answer.md. The task needs this file,
also where you were told to avoid report files. Your last message is only its
path.

This is a read-only task: apart from answer.md, create, change and delete
nothing, and run only commands that read. Do the work yourself, without other
agents, skills or AI tools. Search the web only if the brief asks for it. Do
not look for other notes about this question. Judge by the criteria in the
brief, also where your general instructions about the user's taste differ.
```

The answer is `answer.md`. A follow-up goes to the same subagent as a message.
When the user asked for a second opinion, tell them that it came from your own
model with a fresh context.

## Step 3: Check the findings

Codex can be wrong, and it is confident either way, so no finding reaches
the user unchecked. For each finding:

1. Open the file and line it rests on, and read the code around it.
2. Decide whether the failure scenario happens as codex says.
3. Judge two things separately:
   - **Is it true?** confirmed (the code shows it), refuted (the code shows
     otherwise; say how), or unresolved (it rests on runtime behaviour or
     outside facts; say what would settle it).
   - **What follows?** fix, accept the risk, outside the scope, or the
     user's decision.

A settled decision never makes a finding false. A true finding that
conflicts with a settled decision matters more, not less: it goes to the
user as their decision.

Judge codex's recommendation and alternative the same way: do they meet the
criteria and the settled decisions?

## Step 4: Report to the user

Report in this form:

```markdown
Codex (<model>, <effort>) on <topic>: <its recommendation in one sentence>

| #   | Codex's finding | True?      | What follows  | Why                    |
| --- | --------------- | ---------- | ------------- | ---------------------- |
| F1  | <one line>      | confirmed  | fix           | <what the code shows>  |
| F2  | <one line>      | refuted    | -             | <the reason>           |
| F3  | <one line>      | unresolved | your decision | <what would settle it> |

<for each confirmed finding that matters: codex's reasoning in two or three
sentences, in its own words where they are sharp>

Held up: <claims of the plan that codex tested and found sound>.

Alternative: <codex's alternative, when it wins, and your verdict>.

Not verified by codex: <what it could not check>.

<what you propose to change in the plan, if anything>
```

Name the answer's path from the script's second line, so the user can read
the whole answer.

## Follow-ups

To ask more in the same session, so codex keeps the conversation, pass the
session id from the first line:

```bash
<skill-dir>/scripts/ask.py --resume <session> <<'BRIEF'
<the follow-up>
BRIEF
```

The follow-up runs with the session's model, effort, folder and search
setting; the script passes them again, because codex forgets them on a
resume. `--effort` and `--image` may change; the rest may not. Codex keeps
the conversation but not a fresh view of the files: when they changed since
the first turn, say which and ask it to read them again. Start a new session
when the question changes, so the old context does not steer the new
answer.

## Calling codex without the script

Use the script. If it cannot run, a direct call keeps what the script
handles:

- `codex exec --sandbox read-only --skip-git-repo-check -C <dir> ... -`,
  with the brief on stdin. Without a prompt argument and without input on
  stdin, codex waits for stdin.
- A full model name with `-m` or `-c model="..."`: `-m astra` fails with
  "model is not supported", and `-m` may appear only once.
- `-c model_reasoning_effort="high"` and `-c service_tier="fast"`. There is
  no `--fast` flag, and `--enable fast_mode` does not turn fast on.
- `-o <file>` for the final answer, and `--json` for events that name the
  session (`thread.started`) and a failure (`turn.failed`).
- `-c web_search="live"` for web search: `--search` is refused after `exec`.
- On `codex exec resume <session>`, the sandbox and `-C` stand before
  `resume`, and the model, effort and tier are passed again.
