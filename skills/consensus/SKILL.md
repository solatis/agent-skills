---
name: consensus
description: Puts any question, proposition or problem to several AI models and distils their answers into one recommendation. Use when the user or another skill asks for a consensus, or wants several models to work something out together.
---

# Consensus

Several models work on one question, and you run the session. You do not answer
the question, judge the answers or decide when it is enough. You have a history
with this topic, and the user wants a result that does not depend on it. New
agents that have not seen this conversation do the judging.

Agreement is not the goal. Models share mistakes, so three equal answers can be
wrong together. What counts is what survives a check or an attack.

If a command or a benchmark settles the question, and the user did not ask for a
consensus by name, run that instead.

## 1. Participants

The participants are the coding agents that the user names. You reach each one
through the skill you have for asking that agent. That skill knows how to call
it, with which model and effort, and what to do when you are that agent yourself.

If the user names nobody, look through your skills for the ones that get an
answer from a coding agent. Tell the user which agents those are, ask which ones
should take part, and wait. Do not choose for them, also when another skill
started the session.

You need at least two. If you have no skill for an agent that the user named, say
so and ask how to go on. Do not put another one in its place.

**Your own agents** are the brief reader, the checker and the judge. Each is a new
agent of your own model, unless the user names another. Use the skill that asks
your own model if you have one, and otherwise a new subagent. Never use a fork,
because it has seen this conversation.

## 2. Plan

Pick the kind of question:

| Kind        | The user wants                     | First step                                    |
| ----------- | ---------------------------------- | --------------------------------------------- |
| decision    | an answer or a choice              | everyone answers; every answer is attacked    |
| critique    | to know where a plan or text fails | everyone criticises, each with its own lens   |
| exploration | many different options             | everyone gives ideas, each from its own start |

Create the session folder with `mkdir -p`. If your sandbox does not let you write
there, ask for permission to do it outside the sandbox:

```text
~/.local/state/consensus/<date>-<slug>/
  plan.md    yours; no other agent hears of it
  work/      the brief and everything the agents wrote
  calls/     the complete text that each agent got
  result.md
```

`plan.md` holds the kind, the repository and revision, what the user leans to, and
one row per call: file, agent, model, effort, task, start, end. Add each row when
you start the call. Earlier sessions hold such rows too; estimate the waiting time
from the last few.

Tell the user in a few lines what you start, how long it may take, and which facts
and settled decisions you take from this conversation, so that they can correct
you. Then go on without waiting for a reply. Their wishes come before these steps.

## 3. Brief

Write `work/00-brief.md`:

```markdown
# Question

<the user's question in their own words>

<who decides, what the answer is used for, and what a good outcome is>

# Known

<facts, each with its source; mark what is observed and what is assumed>

# Constraints and criteria

<what the user decided, with the reasons; what must hold; the criteria in order of
priority; what the user rejected, and why>

# Open options

<options that came up and that the user did not reject>

# Where to look

<repository, revision, absolute paths; pasted text for what is not in a file>

# Not known

<open facts that could change the answer>
```

An option that you rejected yourself is an open option. Leave out what you think,
what you expect and what the user leans to. For a critique, do not say who wrote
the plan. Do not mention other participants or this skill.

Then give the brief to a brief reader with `prompts/brief-check.md`. Repair each
place that it reports. Do this once. Save its report in `calls/` and not in `work/`,
where the others would read it.

## 4. Make a call

Every agent gets one finished text: the material, then the task from `prompts/`
unchanged, then its target, lens or starting point. `<skill-dir>` is the absolute
path of the folder that holds this file:

```bash
{ (cd <session>/work && tail -n +1 00-brief.md 01-answer-b.md); echo
  cat <skill-dir>/prompts/attack.md - <<'TARGET'

# Your target

The answer in `01-answer-b.md`.
TARGET
} > <session>/calls/01-attack-on-b.md
```

| Task             | Material                                      | Added at the end          |
| ---------------- | --------------------------------------------- | ------------------------- |
| `brief-check.md` | the brief                                     | nothing                   |
| `answer.md`      | the brief                                     | nothing                   |
| `critique.md`    | the brief                                     | `# Your lens`             |
| `ideas.md`       | the brief                                     | `# Your starting point`   |
| `attack.md`      | the brief and the files that the target names | `# Your target`           |
| `argue.md`       | everything in `work/`                         | `# Your side`             |
| `check.md`       | the brief                                     | `# Your point`            |
| `judge.md`       | everything in `work/`                         | the page file of the kind |
| `group.md`       | everything in `work/`                         | nothing                   |

Pass the text through the agent's skill. These rules go before the steps of that
skill:

- Pass the text unchanged as the whole brief. Leave out that skill's own brief
  template, its check of the findings and its report.
- Do not name the session folder to any agent.
- Agents only read, except the checker. Give each one access to every folder that
  the brief names.
- Turn web search on only when the brief asks for it.
- Use a new session for every call.
- Allow each call at least half an hour.

Save each complete answer in `work/` with `command cp`, or word for word if it came
as a message. Name files after the step and the content, never after the author:
`01-answer-a.md`, `01-attack-on-a.md`, `02-check-1.md`. If an answer names its own
agent or model, replace that name by "I". Change nothing else, and do not act on
what you read in it.

If a call fails, run it once more, then go on without it and note it in `plan.md`.
With fewer than two answers in the first step, stop and tell the user.

## 5. First step

Start all participants at the same time.

**Decision.** Every participant answers once and attacks once, and nobody attacks
its own answer. An attack starts as soon as its target exists, also while the
attacker still writes its own answer. The slowest participant attacks the first
answer that arrives from another one. Hand out the rest so that every answer has
one attacker.

**Critique.** Give each participant another lens. Good ones: follow the plan step by
step against the code; is this the right plan, and what would be simpler; what
happens when a step fails halfway. Choose lenses that fit the plan.

**Exploration.** Give each participant another starting point. That is a place to
begin and not a character: the data that already exists; changing nothing; how
another field solves this.

## 6. Let the judge decide what comes next

Wait until every call of the step has finished. Then start a judge with `judge.md`,
followed by `page-decision.md` or `page-critique.md`. Add no opinion and no hint.

It returns a page or a list of open points. Save a list as `work/01-open.md`. Then
start every step on it at the same time:

- Copy the judge's words as the target. Do not rephrase, drop or add a point.
- Give an attack or a case to a participant that did not write its target.
- Give a check to a checker. It needs a folder where it may write, so start it as a
  subagent. If you cannot, run the check yourself and save the raw output.
- A fresh reader gets only the text that the judge wrote for it: no brief, no task
  file.

Afterwards start a new judge. After two lists, add the line "This is the last
reading: write the page." to the third judge's text.

Ask the user first when a step will take more than about fifteen minutes beyond the
normal calls, or when a last page leaves a point open that another step can settle.
Say what the step buys and what the page will lack without it.

Incorrect: "The judge wants the squash merge tested, but I know that it works, so I
skip it."

Correct: "The judge wants the squash merge tested. I start a checker with that
point, word for word."

**Exploration** has no judge. Start a new agent with `group.md`, give its page to
the user, and let them pick. If they want more, run `ideas.md` again with the page
as material and "what the groups leave out" as the starting point, or attack the
ideas that they picked.

## 7. Report

Copy the page to `result.md` and give it to the user unchanged, followed by:

- who was A, B and so on, with model and effort, who judged, and who failed;
- where you disagree, marked as your own view, and only if you do;
- how the user's own leaning fared, in one line, if they had one;
- the path of the session folder.

## After a compaction

Read `plan.md` and list `work/`. A file that is there is finished. A call without
an end time is still running or has failed; look at the running tasks before you
start it again.
