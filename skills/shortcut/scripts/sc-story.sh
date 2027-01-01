#!/usr/bin/env bash
# Create a Shortcut story and print its id, URL and the sc-<id>/<kebab> branch name.
#
# Usage: sc-story.sh -w <workspace> -t "<Title>" -y <feature|bug|chore> -T "<Team>" \
#                    -s <state-id> -o <owner> [-r <requester>] [-e <epic-id>]
#
#   -w  workspace slug, the path segment in https://app.shortcut.com/<workspace>/
#   -r  requester, defaults to the owner (sc create has no requester flag)
#   -e  epic id; omit for no epic (see sc-release-epic.sh for the release-line lookup)
#
# Env: DRY_RUN=1 prints the sc commands instead of running them.
set -eu

workspace= title= type= team= state= owner= requester= epic=
while getopts 'w:t:y:T:s:o:r:e:' opt; do
  case $opt in
    w) workspace=$OPTARG ;; t) title=$OPTARG ;; y) type=$OPTARG ;; T) team=$OPTARG ;;
    s) state=$OPTARG ;; o) owner=$OPTARG ;; r) requester=$OPTARG ;; e) epic=$OPTARG ;;
    *) exit 2 ;;
  esac
done
for v in workspace title type team state owner; do
  [ -n "${!v}" ] || { echo "missing -${v:0:1}: $v" >&2; exit 2; }
done
requester=${requester:-$owner}

sc() { npx -y @shortcut-cli/shortcut-cli "$@"; }
run() { if [ "${DRY_RUN:-}" = 1 ]; then echo "+ $*" >&2; echo 0; else "$@"; fi; }

# -I makes create print only the id; tr/grep defend against a stray \r or spinner residue.
id=$(run sc create -I -t "$title" -o "$owner" -y "$type" -T "$team" -s "$state" ${epic:+--epic "$epic"} \
  | tr -d "\r" | grep -oE "[0-9]+" | head -n 1)
run sc story "$id" --requester "$requester" -q >/dev/null

kebab=$(printf '%s' "$title" | tr '[:upper:]' '[:lower:]' | sed -E 's/[^a-z0-9]+/-/g; s/^-+|-+$//g')
echo "id=$id"
echo "url=https://app.shortcut.com/$workspace/story/$id"
echo "branch=sc-$id/$kebab"
