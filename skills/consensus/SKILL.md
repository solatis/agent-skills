---
name: consensus
description: Puts any question, proposition or problem to several AI models and distils their answers into one recommendation. Use when the user or another skill asks for a consensus, or wants several models to work something out together.
---

# Consensus

Several models answer a question on their own, their answers are tested against
each other and against the facts, and an agent that took no part writes the
result. You plan and run the session. You do not answer the question.

Agreement is not the goal. Models that see each other's answers start to agree
without being right more often. What counts is which claims survive a check and
an attack.

## When to use something else

A session takes two or three rounds of several minutes each. If the user did
not ask for a consensus by name, use the smaller tool:

- a plan to hold against code: a second opinion from one other model;
- a design question where independent views are enough: the same brief to two
  models, without the later rounds;
- a question that a command or a benchmark settles: run it.

## 1. Participants

The participants are the coding agents that the user names, such as "run a
consensus with X and Y". You reach each one through the skill you have for
asking that agent. That skill knows how to call it, with which model and
effort, and what to do when you are that agent yourself. This skill does not
need to know any of it.

If the user names nobody, look through your skills for the ones that get an
answer from a coding agent. Tell the user which agents those are, ask which
ones should take part, and wait for the answer. Do not choose for them, also
when another skill started the session.

A consensus needs at least two participants. If you have no skill for an agent
that the user named, say so and ask how to go on. Do not put another one in its
place.

## 2. Plan

Create the session folder with `mkdir -p`. If your sandbox does not let you
write there, ask for permission to do it outside the sandbox:

```text
~/.local/state/consensus/<date>-<slug>/
  plan.md        yours; no participant hears of it
  rounds/        the brief, the answers and the checks
  calls/         the complete text that each participant got
  result.md
```

Write `plan.md`:

```markdown
# Plan: <topic>

Repository: <path and revision, or none>
The user's own leaning: <what they said, or none>

| File    | Agent | Model | Effort | Task   | Stance |
| ------- | ----- | ----- | ------ | ------ | ------ |
| 01-a.md | ...   | ...   | ...    | answer | none   |

Rounds: <number>, because <reason>
Failures: <none so far>
```

Each participant uses the default model and effort of its skill, unless the user
says otherwise.

Decide the number of rounds before round 1. Two is normal: answer, then attack.
Add a third, defence, when the decision is expensive to reverse. For a
proposition, round 2 can be a case for and a case against. Do not change the
number later, or you stop when you like the answer.

The user's wishes come first, in whatever words they give them. Tell the user
the plan in a few lines. Once the participants are known, start without waiting
for a reply.

Round 1 has no stances. If the user asks for one from the start, say that the
session then no longer shows what that model itself thinks, and do it.

## 3. Brief

Write `rounds/00-brief.md`:

```markdown
# Question

<the user's question in their own words>

<who decides, what the answer is used for, and what a good outcome is>

# Known

<facts, each with its source; mark what is observed and what is assumed>

# Constraints and criteria

<settled decisions with their reasons; what must hold; the criteria in order of
priority; what was already rejected, and why>

# Where to look

<repository, revision, absolute paths; pasted text for what is not in a file>

# Not known

<open facts that could change the answer>
```

Everyone builds on this text, so your view must not be in it. Leave out what
you think, which answer you expect, and which answer the user leans to; the
last goes into `plan.md`. Do not mention other participants, rounds or this
skill. Put in the user's preferences that matter here as criteria, because
every participant may know some of them from its own instruction files.

## 4. Run a round

Below, `<skill-dir>` is the absolute path of the folder that holds this file. The
tasks are fixed files in `prompts/`:

| File        | Use                                                      |
| ----------- | -------------------------------------------------------- |
| `answer.md` | round 1                                                  |
| `attack.md` | find where an answer, or a shared assumption, fails      |
| `argue.md`  | the strongest case for one side, or for a missing option |
| `defend.md` | reply to the attacks on one answer                       |

Pass them unchanged. From round 2, add the target and the stance at the end.

First put together the complete text for each participant: everything in
`rounds/`, then the task, then the target and the stance.

```bash
{ (cd <session>/rounds && tail -n +1 *.md); echo
  cat <skill-dir>/prompts/attack.md - <<'STANCE'

# Your target

Answer B: the new block format. It was adopted and failed within a year.
STANCE
} > <session>/calls/02-attack-on-b.md
```

In round 1 leave out `- <<'STANCE' ... STANCE`.

Then ask each participant through its skill. Read that skill for how to make the
call, and keep to these rules, which go before its own steps:

- **The text is finished.** Pass the contents of the file from `calls/`
  unchanged as the whole brief. Leave out the skill's own brief template, its
  check of the findings and its report to the user: sections 5 to 8 replace
  them.
- **Only the text.** Do not name the session folder to a participant. It would
  find your plan and the work of the others there.
- **Read-only.** The participant reads the repository of the brief, or an empty
  temporary folder when there is none. Give it access to every other folder that
  the brief names, in the way its skill describes.
- **Web search** only when the brief asks for it. Turn it on where the skill has
  an option for it.
- **A new session every time.** Never continue an earlier session or subagent
  for a next round, because a participant that remembers its own answer defends
  it.
- **All at the same time.** Start every participant of a round before you wait
  for one, and allow each at least half an hour.

When all of them have finished, and not before, copy each complete answer from
the place its skill names into `rounds/` with `command cp`. A summary or your
own retelling is not the answer.

Name round 1 `01-a.md`, `01-b.md` and so on. Later files are named after the
target and never after the author: `02-attack-on-b.md`, `02-case-for.md`,
`03-defence-of-b.md`. Do not edit or summarise an answer. If one names its own
model, replace only that name by "I".

**If a participant fails**, run the same call once more. After that go on
without it and note it in `plan.md`. Do not put another model in its place. With
fewer than two answers in round 1, stop and tell the user.

## 5. Check the facts

Do this after every round, before anyone reads its answers. Find the claims
that decide the matter: those on which the answers differ, those on which all
of them silently rest, and what they say is wrong in the brief. Check each one
that a file, a command or a source can settle. Write `rounds/01-checks.md`, and
`02-checks.md` and so on later:

```markdown
| Claim | In  | Result | Evidence |
| ----- | --- | ------ | -------- |
| ...   | B   | true   | ...      |
```

The result is `true`, `false` or `not settled`. The evidence is what you saw:
the lines, the output, the source. Write no opinion on the answers, and check
the claims you agree with as strictly as the others. Do not correct the brief;
an error in it is a row in this table.

## 6. Hand out the stances

A stance is a job with a target, not a character. "Be critical" is not a stance.

- Each participant gets one target, and never the answer of its own model.
- Give an attack to the model whose own answer already disagreed with the
  target.
- Give every answer an attacker, also the one that you find best. That one first
  of all.
- If all answers agree, attack what they share: "All answers assume that the
  data arrives in order. Find the case where it does not."
- If a reasonable option is missing, let one participant argue for it.
- In a defence, each model gets its own answer. Do not tell it that it wrote it.

Do not hint at what you expect to be found. Add each stance to `plan.md`.

## 7. The result

The page is written by an agent that took no part: a new session of your own
model, unless the user names another writer. Ask it in the same way and under
the same rules, through the skill for it, with `prompts/distil.md` as the task.
If you have no skill for asking your own model, start a new subagent that has
not seen this conversation. Give the writer no target and no stance.

Then hold its page against the files. Every round 1 answer and every attack
marked "shown" must be used, or be refuted by a check. If one is missing, send
the writer the name of the file that it passed over, once, as a follow-up in the
same session, and not what to conclude from it. Copy the page to `result.md`. Do
not edit it.

## 8. Report

Give the user the page as it is, followed by:

- who was A, B and so on, with model and effort, who wrote the page, and who
  failed;
- where you disagree with the page, marked as your own view, and only if you do;
- the path of the session folder.

If the user leaned to an answer beforehand, say in one line how it fared.

## After a compaction

Read `plan.md` and list `rounds/`. A file that is there is finished. A planned
file that is missing is still running or has failed; look at the running tasks
before you start it again.
