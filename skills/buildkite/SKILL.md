---
name: buildkite
description: Buildkite CI from the command line. Invoke whenever a Buildkite build, pipeline, job, agent or queue is mentioned, when CI must be checked, triggered past a branch filter, retriggered, reprioritized or watched, when a build must be ensured for a commit, when a build log must be read, when the bk CLI or api.buildkite.com is used, or when another skill says to ensure, watch or read back a build.
---

# Buildkite

Two interfaces: the `bk` CLI (homebrew) and the REST API at
`https://api.buildkite.com/v2/organizations/<org>`. Both authenticate with
`BUILDKITE_API_TOKEN` from the environment. Prefer the REST API in scripts;
the CLI only works from a directory with a `.bk.yaml`.

Paths that start with `scripts/` are relative to the folder that holds this
file; call them by absolute path.

## Org resolution

`bk` reads `selected_org` from `.bk.yaml` in the current directory, else from
`~/.bk.yaml`. Without either every subcommand fails with "no organization
configured". `scripts/bk-watch.sh` resolves the org the same way, with
`BK_ORG` taking precedence, so it runs from any directory.

`bk api` prints a token warning on stderr; use `2>/dev/null`, never `2>&1`,
before a JSON parser.

## Vocabulary

| Term          | Meaning                                                           |
| ------------- | ----------------------------------------------------------------- |
| Pipeline slug | URL name of the pipeline; usually the repository name             |
| Build number  | Per-pipeline integer, the `<n>` in `/builds/<n>`                  |
| Script job    | `jobs[]` entry with `type == "script"`; the only kind that runs   |
| Build state   | Final: `passed failed canceled skipped not_run blocked`           |
|               | In progress: `creating scheduled running failing canceling`       |
| Job state     | `scheduled` (queued) `running` `passed` `failed` `timed_out` ...  |
| Block step    | `jobs[]` entry with `type == "manual"`; `blocked` until unblocked |

Done means every script job is `passed`. The build-level `state` is
`passed` only then; partial green is not green. `failing` means a job has
failed while others still run: the build is not finished yet. `blocked`
means the build waits on a block step that a person must unblock.

## Builds do not appear on their own

Webhook builds are a per-pipeline setting, and many pipelines have them off
for cost reasons: off for pull requests, off for feature branches, or off
entirely. A pipeline's branch filter (for example `master 3.14.x`) further
restricts which pushes build. Treat "a build will start" as a claim to
verify: after every push, ensure a build exists for the pushed commit,
then reprioritize and watch it. `scripts/bk-watch.sh --commit` does all
three.

## Ensuring and watching a build

```
scripts/bk-watch.sh <slug> <branch> --commit $(git rev-parse <ref>)   # ensure + watch
scripts/bk-watch.sh <slug> <branch> <build-number>                     # watch a known build
scripts/bk-watch.sh <slug> <branch>                                    # newest build on the branch
```

Start it as a background command; you are notified when it exits. Its
first output line comes within seconds: read the output once to get that
line, then act on the exit notification. Do not sleep or poll the output
for the `FINAL` line.

`--commit` looks for the newest build of that commit on the branch and
creates one (past the branch filter) when there is none; the first output
line says which: `build=<n> origin=found|created url=...`. On every poll it
reprioritizes jobs still `scheduled`. Exit codes:

| Exit | Last line                   | Meaning                                                                     |
| ---- | --------------------------- | --------------------------------------------------------------------------- |
| 0    | `FINAL <branch> <n> passed` | All jobs passed.                                                            |
| 1    | `FINAL ... <state>` + logs  | Failed, canceled, skipped or not run; failed job tails.                     |
| 2    | `NOBUILD ...`               | Branch mode: no build within `APPEAR_TIMEOUT`.                              |
| 3    | `STATUS ...`                | Still running after `CHECKPOINT`; rerun with number.                        |
| 4    | `no org ...`                | Set `BK_ORG` or `selected_org`.                                             |
| 5    | `NOBUILD ...`               | Commit mode: build creation failed (token, slug, sha).                      |
| 6    | `BLOCKED ... "<step>" url`  | Waits on a block step; ask the owner to unblock it, then rerun with number. |

Env knobs: `BK_ORG`, `MESSAGE` (build message when creating), `POLL` (30 s),
`CHECKPOINT` (1800 s), `APPEAR_TIMEOUT` (120 s), `PRIORITY` (100).

A build that already exists for the commit is reused even when it failed:
the same commit fails the same way. Retry a flaky job instead, or push a fix.

## Triggering a build by hand

```
bk build create -y --no-input -i -p <org>/<slug> -b <branch> \
  -c $(git rev-parse <ref>) -m "<message>"
```

`-i` bypasses the branch filter; without it the API answers 422 "Branch does
not match". The commit must be the full 40-char SHA or the agent checkout
fails. Run from the repository directory. The build number is the last path
component of the printed URL.

REST equivalent, works from anywhere:

```
curl -sf -H "Authorization: Bearer $BUILDKITE_API_TOKEN" -X POST \
  https://api.buildkite.com/v2/organizations/<org>/pipelines/<slug>/builds \
  -d '{"commit":"<full-sha>","branch":"<branch>","ignore_pipeline_branch_filters":true}'
```

(`bk api --method POST pipelines/<slug>/builds --data '...'` sends the same
request from a directory with `.bk.yaml`.)

## Inspecting builds and jobs

- `GET <base>/builds?branch=<branch>&commit=<sha>&per_page=1` is the newest
  build of a commit on a branch (`<base>` = `.../pipelines/<slug>`); drop
  `commit=` for the newest on the branch.
- Every build of a commit with its state, newest first, on one line; a
  caller that must know whether a given head has passed uses this rather
  than its memory of having created a build:

  ```
  bk api "pipelines/<slug>/builds?commit=$(git rev-parse HEAD)" 2>/dev/null \
    | python3 -c 'import sys,json; print(*[(b["number"], b["state"]) for b in json.load(sys.stdin)] or ["none"])'
  ```

  `curl -sf -H "Authorization: Bearer $BUILDKITE_API_TOKEN" "<base>/builds?commit=<sha>"`
  is the same query from a directory without `.bk.yaml`.

- `GET <base>/builds/<n>` or `bk build view <n> -p <slug> --json`: `state`,
  `web_url`, `jobs[]` each with `id`, `name`, `state`, `web_url`.
- Raw log: `GET <base>/builds/<n>/jobs/<id>/log.txt`. Every line is wrapped
  in `ESC _bk;t=<ms> BEL`; strip with
  `LC_ALL=C sed -E $'s/\x1b_bk;t=[0-9]+\x07//g; s/\r//g'`.
- `gh pr checks <n>` shows what Buildkite reported to GitHub, which lags the
  API by up to a minute and is empty when the pipeline has no GitHub status
  integration.

## Priority

There is no build-level priority. Jobs are reprioritized one by one, and
only once the pipeline-upload step has created them:

```
PUT <base>/builds/<n>/jobs/<job-id>/reprioritize   {"priority": 100}
bk job reprioritize <job-uuid> 100 -y --no-input
```

Running jobs are unaffected. Cancelling a build may be blocked by the
permission classifier; reprioritizing is not.

## Reading a failure

| Shape                                  | First action                                                   |
| -------------------------------------- | -------------------------------------------------------------- |
| Every job of one OS, same error        | Control build on an unchanged base branch; infra drift if red. |
| One job, error in the changed code     | Read that job's log, fix, push, ensure + watch the new build.  |
| One job, error unrelated to the change | Retry once; green on retry means flaky, report it.             |
| Pipeline-upload step itself            | The pipeline generator broke; read the upload step's log.      |

Retry one job in the same build (a new build of the same commit is not a
retry: `--commit` reuses the failed one):

```
PUT <base>/builds/<n>/jobs/<job-id>/retry
bk job retry <job-uuid>
```

Then watch the build again with `scripts/bk-watch.sh <slug> <branch> <n>`.
