---
name: gemini
description: Gets a second opinion from a Google Gemini model, through Antigravity's agy CLI, on a plan, design, decision, diagnosis or argument, and weighs its answer against the code. Use it whenever the user says "ask gemini", "gemini second opinion", "what does gemini think", "run it past gemini", "check this with gemini", "ask agy" or "ask antigravity", and whenever another skill or step says to consult gemini. Covers the model family and effort to pass, how to brief Gemini, how to run it, how to check and report its findings, and follow-up questions. Not for a request for a second opinion that names no model, and not for having gemini write code.
---

# Gemini second opinions

Gemini is a second model with its own reasoning. Its value is a reading that
is not anchored on yours. The user mostly wants it on complex plans and
designs, where the useful answer is nuanced: an assumption that does not
hold, a case the plan misses, a better shape, or a sound reason to keep the
plan as it is. Everything below serves that use.

## Scope

Use Gemini here to read and reason, not to change things:

- It runs read-only. It reads files and runs read-only commands to check
  claims, and it writes nothing.
- A diff that needs a second opinion goes through the path below, with a
  brief you write.
- Do not hand Gemini an implementation task. The user did not ask for Gemini
  to write code, and two agents editing one tree collide.

When the user wants several models, give each the same brief and run them at
the same time. Do not show one the answer of another. Report where they agree
and where they differ, and check the findings of all: agreement is not proof.

## Defaults

| Setting | Value                     | Why                                   |
| ------- | ------------------------- | ------------------------------------- |
| Model   | `carbon` (newest version) | Google's most capable reasoning model |
| Effort  | `medium`                  | `high` took 16 to 34 minutes a call   |
| Access  | read-only                 | Gemini reads to verify, never writes  |

Keep these unless the user names another model or effort. `--model` takes a
family, `carbon`, `neon`, `helium` or `hydrogen`, which the script resolves to
the newest version that `agy models` lists, or a full name such as
`gemini-4-neon`. Efforts are `low`, `medium`, `high` and `xhigh`, as far as
the model offers them; the script refuses one it does not. Go higher than
`medium` only when the user asks. agy has no fast mode.

## Step 1: Write the brief

Gemini has not seen this conversation, the plan or what was ruled out. The
script tells it to follow the repository's instruction file (`AGENTS.md`), and
it knows nothing else of the context. The brief is everything else it knows.
Name in it every folder outside `--cd` that Gemini needs, and pass each with
`--add-dir`. Fill in this skeleton; the bracketed parts are yours, the rest
stays as written:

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

Give Gemini the material, not your conclusion. If you write "I think step 3
is wrong, confirm", you get your own opinion back. Your doubts go in as open
questions next to the others, without saying which way you lean. Do include
the reasons behind settled decisions and rejected alternatives: they are
evidence, and a review without them is weaker.

When another skill gives you the finished text, pass that text unchanged in
place of this brief. That skill then also says what happens with the answer,
so leave out steps 3 and 4.

## Step 2: Run it

If you are Gemini yourself, use a subagent instead of the script: see the end
of this step.

Pass the brief on stdin; the script prints the answer. `<skill-dir>` is the
absolute path of the folder that holds this file:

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
outside. Without it agy denies the read, because nobody can answer
its permission prompt, and Gemini goes on without the file. The run still
exits with 0, and only the answer may say what is missing.

The output starts with two lines, then Gemini's answer:

```text
model: gemini-4-carbon, effort: medium, session: 722199a4-...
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

### If you are Gemini yourself

Start a subagent, which needs no second process. Take a new one that has not
seen this conversation, never a fork. In agy it runs with the model and effort
of your own session, which is fine when the user named none; say which they
were. If the user named a model or effort that the subagent would not get, or if
you cannot start subagents, run the script.

Make a folder with `mktemp -d`, write the brief to `brief.md` in it, and give
the subagent this prompt:

```text
Read <folder>/brief.md completely. It is your whole task.

Your last message is your complete answer, in full and not a summary of it.
Write no file: a write is refused here and ends your work.

This is a read-only task: create, change and delete nothing, and run only
commands that read. Do the work yourself, without other agents, skills or AI
tools. Search the web only if the brief asks for it. Do not look for other notes
about this question. Judge by the criteria in the brief, also where your general
instructions about the user's taste differ.
```

Save that message word for word as `answer.md` in the folder; that file is the
answer. A follow-up goes to the same subagent as a message.
When the user asked for a second opinion, tell them that it came from your own
model with a fresh context.

## Step 3: Check the findings

Gemini can be wrong, and it is confident either way, so no finding reaches
the user unchecked. For each finding:

1. Open the file and line it rests on, and read the code around it.
2. Decide whether the failure scenario happens as Gemini says.
3. Judge two things separately:
   - **Is it true?** confirmed (the code shows it), refuted (the code shows
     otherwise; say how), or unresolved (it rests on runtime behaviour or
     outside facts; say what would settle it).
   - **What follows?** fix, accept the risk, outside the scope, or the
     user's decision.

A settled decision never makes a finding false. A true finding that
conflicts with a settled decision matters more, not less: it goes to the
user as their decision.

Judge Gemini's recommendation and alternative the same way: do they meet the
criteria and the settled decisions?

## Step 4: Report to the user

Report in this form:

```markdown
Gemini (<model>, <effort>) on <topic>: <its recommendation in one sentence>

| #   | Gemini's finding | True?      | What follows  | Why                    |
| --- | ---------------- | ---------- | ------------- | ---------------------- |
| F1  | <one line>       | confirmed  | fix           | <what the code shows>  |
| F2  | <one line>       | refuted    | -             | <the reason>           |
| F3  | <one line>       | unresolved | your decision | <what would settle it> |

<for each confirmed finding that matters: Gemini's reasoning in two or three
sentences, in its own words where they are sharp>

Held up: <claims of the plan that Gemini tested and found sound>.

Alternative: <Gemini's alternative, when it wins, and your verdict>.

Not verified by Gemini: <what it could not check>.

<what you propose to change in the plan, if anything>
```

Name the answer's path from the script's second line, so the user can read
the whole answer.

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
