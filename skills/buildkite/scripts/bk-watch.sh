#!/usr/bin/env bash
# Ensure a Buildkite build exists, reprioritize its queued jobs, and watch it to
# completion. Talks to the REST API with curl so it works from any directory (the
# bk CLI needs a .bk.yaml with selected_org in the cwd).
#
# Usage:
#   bk-watch.sh <pipeline-slug> <branch>                 newest build on the branch (waits APPEAR_TIMEOUT)
#   bk-watch.sh <pipeline-slug> <branch> <build-number>  that build
#   bk-watch.sh <pipeline-slug> <branch> --commit <sha>  newest build of that commit on the branch;
#                                                        none -> create one past the branch filter
#
# Env:
#   BUILDKITE_API_TOKEN  required
#   BK_ORG               org slug; else selected_org from ./.bk.yaml, else ~/.bk.yaml
#   MESSAGE              message of a build this script creates   (default "bk-watch <branch>")
#   POLL                 seconds between polls                    (default 30)
#   CHECKPOINT           seconds before a status exit             (default 1800)
#   APPEAR_TIMEOUT       seconds to wait for a build to appear    (default 120; branch mode only)
#   PRIORITY             priority given to queued jobs            (default 100)
#
# First line of output: "build=<n> origin=<found|created> url=<web url>"
#
# Exit codes:
#   0  passed                      "FINAL <branch> <n> passed"
#   1  failed/canceled/skipped/not_run  "FINAL <branch> <n> <state>" + tail of each failed job log
#   2  no build appeared for the branch within APPEAR_TIMEOUT (branch mode)
#   3  checkpoint reached, build still running -> "STATUS ..."; rerun with the build number
#   4  no org configured
#   5  build creation failed (commit mode)
#   6  waiting on a manual block step  "BLOCKED <branch> <n> \"<step>\" <url>"; unblock, rerun with the build number
set -u

slug=${1:?pipeline slug}
branch=${2:?branch}
shift 2
build= commit=
case "${1:-}" in
  --commit) commit=${2:?sha}; shift 2 ;;
  "") ;;
  *) build=$1; shift ;;
esac
poll=${POLL:-30}
checkpoint=${CHECKPOINT:-1800}
appear_timeout=${APPEAR_TIMEOUT:-120}
priority=${PRIORITY:-100}
: "${BUILDKITE_API_TOKEN:?BUILDKITE_API_TOKEN not set}"

# Same lookup order as the bk CLI, with the env var on top so callers can pin it.
resolve_org() {
  [ -n "${BK_ORG:-}" ] && { echo "$BK_ORG"; return; }
  for f in ./.bk.yaml "$HOME/.bk.yaml"; do
    [ -f "$f" ] && sed -nE 's/^selected_org:[[:space:]]*//p' "$f" | head -n 1 | grep . && return
  done
  return 1
}
org=$(resolve_org) || { echo "no org: set BK_ORG or selected_org in .bk.yaml"; exit 4; }

base="https://api.buildkite.com/v2/organizations/$org/pipelines/$slug"
api() { curl -sf -H "Authorization: Bearer $BUILDKITE_API_TOKEN" "$@"; }
# Prints field $1 of a JSON object, or of the first element of a JSON list; empty on no/invalid input.
json_field() {
  python3 -c '
import json, sys
try:
    d = json.load(sys.stdin)
except ValueError:
    sys.exit(0)
d = d[0] if isinstance(d, list) and d else d
print(d.get(sys.argv[1], "") if isinstance(d, dict) else "")
' "$1"
}

# $1: extra query (e.g. "&commit=<sha>"). Prints the newest matching build number or nothing.
latest_build() { api "$base/builds?branch=$branch&per_page=1$1" | json_field number; }

origin=found
if [ -n "$commit" ]; then
  build=$(latest_build "&commit=$commit")
  if [ -z "$build" ]; then
    # ignore_pipeline_branch_filters: the branch filter only governs webhook builds.
    build=$(api -X POST -H "Content-Type: application/json" "$base/builds" \
      -d "{\"commit\":\"$commit\",\"branch\":\"$branch\",\"message\":\"${MESSAGE:-bk-watch $branch}\",\"ignore_pipeline_branch_filters\":true}" \
      | json_field number)
    [ -n "$build" ] || { echo "NOBUILD $branch: could not create build for $commit on $org/$slug"; exit 5; }
    origin=created
  fi
elif [ -z "$build" ]; then
  waited=0
  while [ -z "$build" ] && [ "$waited" -lt "$appear_timeout" ]; do
    build=$(latest_build "")
    [ -n "$build" ] || { sleep 10; waited=$((waited + 10)); }
  done
  [ -n "$build" ] || { echo "NOBUILD $branch: no build on $org/$slug after ${appear_timeout}s"; exit 2; }
fi

echo "build=$build origin=$origin url=https://buildkite.com/$org/$slug/builds/$build"

bumped_file=$(mktemp)
trap 'rm -f "$bumped_file"' EXIT
start=$(date +%s)

# stdin: build json. stdout: "<state>|<counts>|<failed job ids>|<scheduled job ids>"
summarize() {
  python3 -c '
import json, sys, collections
b = json.load(sys.stdin)
jobs = [j for j in b["jobs"] if j.get("type") == "script"]
counts = collections.Counter(j["state"] for j in jobs)
failed = [j["id"] for j in jobs if j["state"] in ("failed", "timed_out")]
scheduled = [j["id"] for j in jobs if j["state"] == "scheduled"]
print("|".join([b["state"], " ".join(f"{k}={v}" for k, v in sorted(counts.items())),
                " ".join(failed), " ".join(scheduled)]))
'
}

# $1: build json, $2: job id. Prints header and last 60 log lines of the job
# (the raw log wraps a _bk;t=<ms> timestamp in ESC ... BEL before every line).
report_failed_job() {
  printf '%s' "$1" | python3 -c '
import json, sys
jid = sys.argv[1]
for j in json.load(sys.stdin)["jobs"]:
    if j["id"] == jid:
        print("--- FAILED", j["name"], j["web_url"])
' "$2"
  api "$base/builds/$build/jobs/$2/log.txt" | LC_ALL=C sed -E $'s/\x1b_bk;t=[0-9]+\x07//g; s/\r//g' | tail -n 60
}

# stdin: build json. Prints the labels of the block steps waiting to be unblocked, comma-separated.
blocked_steps() {
  python3 -c '
import json, sys
jobs = json.load(sys.stdin)["jobs"]
print(", ".join(j.get("label") or j.get("name") or j["id"]
                for j in jobs if j.get("type") == "manual" and j["state"] == "blocked"))
'
}

while :; do
  json=$(api "$base/builds/$build") || { sleep "$poll"; continue; }
  IFS='|' read -r state counts failed scheduled <<<"$(printf '%s' "$json" | summarize)"

  for id in $scheduled; do
    grep -q "$id" "$bumped_file" && continue
    api -X PUT -H "Content-Type: application/json" -d "{\"priority\": $priority}" \
      "$base/builds/$build/jobs/$id/reprioritize" >/dev/null && echo "$id" >>"$bumped_file"
  done

  case "$state" in
    passed)
      echo "FINAL $branch $build passed ($counts)"; exit 0 ;;
    failed|canceled|skipped|not_run)
      echo "FINAL $branch $build $state ($counts)"
      for id in $failed; do report_failed_job "$json" "$id"; done
      exit 1 ;;
    blocked)
      echo "BLOCKED $branch $build \"$(printf '%s' "$json" | blocked_steps)\" https://buildkite.com/$org/$slug/builds/$build"
      exit 6 ;;
  esac

  if [ $(( $(date +%s) - start )) -ge "$checkpoint" ]; then
    echo "STATUS $branch $build $state ($counts) after ${checkpoint}s; rerun: bk-watch.sh $slug $branch $build"
    exit 3
  fi
  sleep "$poll"
done
