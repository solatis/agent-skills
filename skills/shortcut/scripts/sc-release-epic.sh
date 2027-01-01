#!/usr/bin/env bash
# Print the id of the in-progress epic with the lowest semantic version whose
# name matches a pattern. Default pattern: "<x>.<y>.<z> Release".
#
# Usage: sc-release-epic.sh [-p '<python regex with three numeric groups>']
# Exit 1 when no in-progress epic matches.
set -eu

pattern='^(\d+)\.(\d+)\.(\d+) Release$'
while getopts 'p:' opt; do
  case $opt in p) pattern=$OPTARG ;; *) exit 2 ;; esac
done

npx -y @shortcut-cli/shortcut-cli epics 2>/dev/null | python3 -c '
import re, sys
pattern = re.compile(sys.argv[1])
# "sc epics" prints one block per epic starting with "#<id> <name>", then "State: ..." lines.
blocks = re.split(r"\n(?=#\d+ )", sys.stdin.read())
hits = []
for b in blocks:
    if not re.search(r"^State:\s+in progress", b, re.M):
        continue
    head = re.match(r"#(\d+) (.*)", b)
    m = head and pattern.search(head.group(2).strip())
    if m:
        hits.append((tuple(int(x) for x in m.groups()), head.group(1)))
if not hits:
    sys.exit("no in-progress epic matches " + sys.argv[1])
print(min(hits)[1])
' "$pattern"
