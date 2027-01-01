#!/usr/bin/env bash
# Print an owner's unstarted stories that name a GitHub repository: the
# repository's name as a word in the title or the description, or a branch or
# pull request of the story in that repository.
#
# Usage: sc-unstarted.sh -o <owner mention name> -r <github owner>/<repo>
#
# Prints one tab-separated line per story: id, epic id (- for none), title, URL.
#
# Owner and state go to the search endpoint as query operators. Passed as
# option flags instead (sc search -o, -s), the CLI filters on the client and
# returns part of the stories without a warning.
set -eu

owner= repo=
while getopts 'o:r:' opt; do
  case $opt in o) owner=$OPTARG ;; r) repo=$OPTARG ;; *) exit 2 ;; esac
done
[ -n "$owner" ] && [ -n "$repo" ] || { echo "usage: sc-unstarted.sh -o <owner> -r <github owner>/<repo>" >&2; exit 2; }

sc() { npx -y @shortcut-cli/shortcut-cli "$@"; }

# One page of the search as JSON; an empty cursor asks for the first page.
search_page() {
  sc api /search/stories -f "query=owner:$owner is:unstarted" -f page_size=25 ${1:+-f "next=$1"} 2>/dev/null
}

# The name matches case-sensitively, because repository names are lowercase
# and a product of the same name is written capitalized in prose ("QuasarDB").
# A dot followed by a word character ends no match, so a host name or a
# module path that starts with the name ("quasardb.atlassian.net") is no hit.
print_matches() {
  python3 -I -c '
import json, re, sys
repo = sys.argv[1]
word = re.compile(r"(?<![\w.-])" + re.escape(repo.split("/")[1]) + r"(?![\w-]|\.\w)")
links = ("https://github.com/" + repo + "/").lower()
for s in json.load(sys.stdin)["data"]:
    urls = [x["url"].lower() for x in s["branches"] + s["pull_requests"]]
    named = word.search(s["name"]) or word.search(s["description"] or "")
    if named or any(u.startswith(links) for u in urls):
        print("\t".join([str(s["id"]), str(s["epic_id"] or "-"), s["name"], s["app_url"]]))
' "$repo"
}

next_cursor() {
  python3 -I -c '
import json, sys, urllib.parse
n = json.load(sys.stdin).get("next")
print(urllib.parse.parse_qs(urllib.parse.urlparse(n).query)["next"][0] if n else "")
'
}

cursor=
while :; do
  page=$(search_page "$cursor")
  printf '%s' "$page" | print_matches
  cursor=$(printf '%s' "$page" | next_cursor)
  [ -n "$cursor" ] || break
done
