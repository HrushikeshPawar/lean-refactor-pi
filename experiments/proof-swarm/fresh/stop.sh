#!/bin/bash
# Kill exactly the PIDs in <run>/pids.txt and their process trees.
HERE=$(dirname "$(readlink -f "$0")")
tree() { local c; for c in $(pgrep -P "$1"); do tree "$c"; done; echo "$1"; }
while read -r cli a pid; do pids=$(tree "$pid"); kill $pids 2>/dev/null && echo "killed $cli $a $pid" || echo "gone $cli $a $pid"; done < $HERE/$1/pids.txt
