---
name: shortcut
description: Shortcut (app.shortcut.com) project management from the command line. Invoke whenever a Shortcut story, ticket, epic, workflow state or the sc CLI (npx @shortcut-cli/shortcut-cli) is mentioned, when a story must be created, read, searched, commented, moved to another state or linked to a branch or PR, when a story is named by its id, an sc-<id> or QDB-<id> key or its URL, when the current release epic must be found, when an owner's unstarted stories that name a repository must be listed, or when another skill or workflow says to create, read, list or complete a story.
---

# Shortcut

`sc` is not installed; every call is `npx -y @shortcut-cli/shortcut-cli`.
Define `sc() { npx -y @shortcut-cli/shortcut-cli "$@"; }` in scripts. Auth
is the token in `~/.config/shortcut-cli/config.json`, which `sc install`
writes; `SHORTCUT_API_TOKEN` in the environment takes its place when set,
and it is not set on this machine. Never print or copy that file. Spinner
and progress go to stderr, stdout is clean: pipe `2>/dev/null` before
parsing.

The scripts below are in `scripts/`, in the folder that holds this file; call
them by absolute path.

## Commands

- `sc create -I -t "<Title>" -o <owner> -y <feature|bug|chore> -T "<Team>" -s <state-id> [--epic <id>]`
  creates a story; `-I` prints only the new id. There is no requester flag on
  create.
- `sc story <id>` shows title, state, epic, owner, URL. `-q` suppresses the
  spinner.
- `sc story <id> --requester <user>` sets the requester.
- `sc story <id> -s <state-id>` changes state; `-c "<text>"` adds a comment.
- `sc epics` lists epics as `#<id> <name>` blocks with a `State:` line.
- `sc workflows` lists workflows and their state ids. State ids are
  per-workspace integers; look them up once and record them in the skill
  that owns the workspace.

## Story references

A story is named by its id (`20192`), by the key in a branch name or a PR
title (`sc-20192`, `QDB-20192`), or by its URL
(`https://app.shortcut.com/<workspace>/story/<id>`, often with a title slug
after the id). Each of them stands for the id, and `sc story <id>` reads it.

## Reading a story

`sc story <id> -q` shows the epic by name and id. The branches and pull
requests are in the whole story, which the API prints as JSON:

```
sc api /stories/<id> 2>/dev/null
```

`epic_id` is the epic. Each entry of `branches` has a `name` and a `url`,
`https://github.com/<owner>/<repo>/tree/<branch>`, which names its
repository. Each entry of `pull_requests` has a `url`, a `number`, a
`target_branch_name`, and `merged` and `closed` flags.

## Searching

`sc search -q <operator>...` passes its arguments to Shortcut's search
endpoint as operators and pages through every result:
`owner:<mention name>`, `is:unstarted`, `epic:<id>`, `team:<name>`,
`state:"<name>"`, `has:branch`, `!has:epic`. Filter with operators, never
with the option flags `-o`, `-s` or `--epic`: the CLI applies those on the
client to a partial list and returns part of the stories without a warning.
`sc epic stories <id>` lists a whole epic.

## scripts/sc-story.sh

```
sc-story.sh -w <workspace> -t "<Title>" -y <feature|bug|chore> -T "<Team>" \
  -s <state-id> -o <owner> [-r <requester>] [-e <epic-id>]
```

Creates the story, sets the requester (default: owner) and prints:

```
id=<id>
url=https://app.shortcut.com/<workspace>/story/<id>
branch=sc-<id>/<kebab-title>
```

The kebab title is the title lowercased with non-alphanumerics collapsed to
`-` and trimmed. `DRY_RUN=1` prints the `sc` commands instead of running them.

## scripts/sc-release-epic.sh

```
sc-release-epic.sh [-p '<regex with x.y.z group>']
```

Prints the id of the in-progress epic with the lowest semantic version whose
name matches the pattern (default `^(\d+)\.(\d+)\.(\d+) Release$`). Exits 1
when none matches. Several release epics are usually in progress at once;
the lowest is the current production line.

## scripts/sc-unstarted.sh

```
sc-unstarted.sh -o <mention name> -r <github owner>/<repo>
```

Lists the owner's unstarted stories that name the repository, one
tab-separated line per story: id, epic id (`-` for none), title, URL. A
story names the repository when the repository's name stands as a word in
its title or description, or when one of its branches or pull requests is
in that repository. The name matches case-sensitively, so the product name
"QuasarDB" in a description does not match the repository `quasardb`. The
script searches with operators, as "Searching" says.

## GitHub integration

With the GitHub integration enabled on the workspace:

- pushing a branch named `sc-<id>/...` attaches it to story `<id>`;
- opening a PR from that branch moves the story to the workflow's "review"
  state;
- an approving review moves it to the "deploy" state;
- nothing moves it to the done state; do that with `sc story <id> -s`.

Leave the review and deploy states to the integration; setting them by hand
races with it.
