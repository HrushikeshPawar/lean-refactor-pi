#!/bin/bash
# Kills exactly the PIDs recorded by the launch scripts (kit/pids.txt).
S=$(dirname "$(readlink -f "$0")")
while read -r row lane pid; do
  [ -z "$pid" ] && continue
  # A sandboxed agent runs inside bwrap, which forks the agent; kill the whole tree, children first,
  # or the agent is orphaned when its wrapper dies. Still only the PIDs launch recorded and their descendants.
  tree() { local c; for c in $(pgrep -P "$1"); do tree "$c"; done; echo "$1"; }
  pids=$(tree "$pid")
  if kill $pids 2>/dev/null; then echo "killed $row $lane $pid (+$(( $(echo $pids | wc -w) - 1 )) children)"; else echo "gone $row $lane $pid"; fi
done < $S/pids.txt
